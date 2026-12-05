"""Corpus público veterinario. No accede a historias privadas ni al índice del agente."""
from __future__ import annotations

import argparse
from collections import Counter
from contextlib import contextmanager
from datetime import datetime, timezone
import fcntl
import hashlib
from html import escape
import json
import logging
from pathlib import Path
import re
import time
from urllib.parse import urlparse

import pymupdf
from fulltext import download_xml, parse_xml, parse_html, reading_html
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

API_URL = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"
DEFAULT_OUTPUT = Path(__file__).resolve().parent / "dataset"
MAX_PDF_BYTES = 50 * 1024 * 1024
SPECIES = {"dog": r"\b(dogs?|canine)\b", "cat": r"\b(cats?|feline)\b"}
SPECIALTIES = {
    "cardiologia": r"cardiac|cardiomyopathy|heart|cardiology",
    "neurologia": r"neurolog|seizure|encephal|spinal",
    "dermatologia": r"dermat|cutaneous|skin",
    "oncologia": r"neoplas|tumou?r|carcinoma|lymphoma|cancer",
    "nefrologia_urologia": r"renal|kidney|urinar|urolog",
    "endocrinologia": r"diabet|thyroid|adrenal|endocrin",
    "gastroenterologia": r"gastro|intestin|hepatic|liver|pancreat",
    "traumatologia": r"fracture|orthop|trauma",
    "oftalmologia": r"ophthalm|ocular|cornea|retina",
    "infecciosas_parasitologia": r"infect|parasite|parvovirus|myiasis",
}


def accepted_license(value):
    """Lista positiva completa: no aceptar 'cc by-nc' por coincidencia parcial."""
    normalized = re.sub(r"[\s_-]+", " ", str(value or "").strip().lower())
    if re.fullmatch(r"cc by(?: \d\.\d)?", normalized):
        return "CC-BY"
    if re.fullmatch(r"cc0(?: \d\.\d)?", normalized):
        return "CC0"
    if re.fullmatch(r"https?://creativecommons\.org/licenses/by/\d\.\d/?", str(value or "").lower()):
        return "CC-BY"
    if re.fullmatch(r"https?://creativecommons\.org/publicdomain/zero/1\.0/?", str(value or "").lower()):
        return "CC0"
    return None


def classify(text):
    return ([name for name, pattern in SPECIES.items() if re.search(pattern, text, re.I)],
            [name for name, pattern in SPECIALTIES.items() if re.search(pattern, text, re.I)] or ["sin_clasificar"])


def build_query(species, keyword, document_format="pdf"):
    species_query = {"all": "(dog OR canine OR cat OR feline)",
                     "dog": "(dog OR canine)", "cat": "(cat OR feline)"}[species]
    query = f'{species_query} AND OPEN_ACCESS:y AND HAS_PDF:y AND PUB_TYPE:"case reports"'
    if document_format == "xml":
        query = query.replace(" AND HAS_PDF:y", " AND IN_EPMC:y")
    if keyword:
        # Admitir texto literal, no operadores de consulta introducidos por el usuario.
        if not re.fullmatch(r"[\w\s-]{1,120}", keyword):
            raise ValueError("keyword admite letras, números, espacios y guiones (máximo 120)")
        query += f' AND "{keyword}"'
    return query


def session():
    client = requests.Session()
    retry = Retry(total=3, backoff_factor=1, status_forcelist=[429, 500, 502, 503, 504],
                  allowed_methods=["GET"], respect_retry_after_header=True)
    client.mount("https://", HTTPAdapter(max_retries=retry))
    client.headers["User-Agent"] = "SUPERKANES-veterinary-corpus/1.0"
    return client


def candidates(client, query, max_pages=100):
    cursor, seen = "*", set()
    for _ in range(max_pages):
        response = client.get(API_URL, params={"query": query, "format": "json", "resultType": "core",
                                              "pageSize": 25, "cursorMark": cursor}, timeout=(10, 60))
        response.raise_for_status()
        data = response.json()
        if "resultList" not in data:
            raise ValueError("Respuesta de búsqueda sin resultList")
        results = data["resultList"].get("result", [])
        yield from results
        next_cursor = data.get("nextCursorMark")
        if not results or not next_cursor or next_cursor == cursor or next_cursor in seen:
            return
        seen.add(cursor)
        cursor = next_cursor
        time.sleep(0.2)


def atomic_write(path, content):
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_bytes(content if isinstance(content, bytes) else content.encode("utf-8"))
    temporary.replace(path)


@contextmanager
def dataset_lock(root):
    root.mkdir(parents=True, exist_ok=True)
    with (root / ".extractor.lock").open("a") as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise RuntimeError("Otro extractor está usando esta carpeta") from exc
        try:
            yield
        finally:
            fcntl.flock(handle, fcntl.LOCK_UN)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def load_records(root):
    records = []
    paths = sorted((root / "records").glob("*.json"))
    if not paths and (root / "metadata.json").is_file():
        previous = json.loads((root / "metadata.json").read_text(encoding="utf-8"))
        if previous:
            raise ValueError("Existen metadatos sin records; use otra salida o recupere los registros originales")
    for path in paths:
        record = json.loads(path.read_text(encoding="utf-8"))
        # No declarar completa una colección cuyos archivos desaparecieron o cambiaron.
        for field, hash_field in [("original_file" if "original_file" in record else "pdf_file", "sha256"), ("text_file", "text_sha256"), *([("html_file", "html_sha256")] if "html_file" in record else [])]:
            artifact = (root / record[field]).resolve()
            if not artifact.is_relative_to(root.resolve()):
                raise ValueError(f"Ruta fuera del dataset: {path.name}")
            if not artifact.is_file() or digest(artifact.read_bytes()) != record[hash_field]:
                raise ValueError(f"Archivo ausente o hash inválido: {path.name} / {field}")
        records.append(record)
    return records


def export_records(root, records):
    metadata = [{key: value for key, value in record.items() if key not in ("text", "pages", "sections", "tables", "references", "figure_captions")}
                for record in records]
    atomic_write(root / "metadata.json", json.dumps(metadata, ensure_ascii=False, indent=2))
    atomic_write(root / "dataset.jsonl", "".join(json.dumps(record, ensure_ascii=False) + "\n" for record in records))
    links = []
    for record in records:
        target = record.get("html_file") or record.get("pdf_file") or record.get("original_file")
        links.append('<li><a href="' + escape(target, quote=True) + '">' +
                     escape(record.get("title") or record["id"]) + '</a> — ' +
                     escape(record["license"]) + ' — pendiente de revisión</li>')
    atomic_write(root / "index.html", '<!doctype html><html lang="es"><meta charset="utf-8">'
                 '<title>Bibliografía veterinaria SUPERKANES</title><body><h1>Bibliografía veterinaria</h1>'
                 '<p>' + str(len(records)) + ' artículos. Texto extraído; imágenes y suplementos no incluidos. '
                 'Revisión veterinaria pendiente.</p><ol>' + ''.join(links) + '</ol></body></html>')



def pdf_urls(article):
    # Usar enlaces suministrados por Europe PMC; no construir rutas PDF por título.
    return [item["url"] for item in article.get("fullTextUrlList", {}).get("fullTextUrl", [])
            if item.get("documentStyle") == "pdf" and item.get("availabilityCode") == "OA"
            and urlparse(item.get("url", "")).scheme == "https"]


def download_pdf(client, urls):
    errors = []
    for url in urls:
        try:
            with client.get(url, stream=True, timeout=(10, 60)) as response:
                response.raise_for_status()
                chunks, size = [], 0
                for chunk in response.iter_content(65536):
                    size += len(chunk)
                    if size > MAX_PDF_BYTES:
                        raise ValueError("PDF excede 50 MiB")
                    chunks.append(chunk)
                data = b"".join(chunks)
                if not data.startswith(b"%PDF-"):
                    raise ValueError("La respuesta no es un PDF; puede ser una página de acceso")
                return data, response.url
        except (requests.RequestException, ValueError) as exc:
            errors.append(f"{url}: {exc}")
    raise ValueError("Sin PDF descargable: " + "; ".join(errors))


def extract_pages(data):
    with pymupdf.open(stream=data, filetype="pdf") as document:
        if document.needs_pass or document.page_count == 0:
            raise ValueError("PDF protegido o sin páginas")
        pages = [{"page": i + 1, "text": page.get_text(sort=True)} for i, page in enumerate(document)]
    for page in pages:
        page["needs_ocr"] = not bool(page["text"].strip())
    return pages


def normalized_doi(article):
    return str(article.get("doi") or "").strip().lower().removeprefix("https://doi.org/")


def collect(args, client):
    root = args.output.resolve()
    document_format = getattr(args, "format", "pdf")
    query = build_query(args.species, args.keyword, document_format)
    with dataset_lock(root):
        for directory in ("pdfs", "texts", "records", "originals", "html"):
            (root / directory).mkdir(exist_ok=True)
        logging.basicConfig(filename=root / "errors.log", level=logging.WARNING,
                            format="%(asctime)s %(levelname)s %(message)s", force=True)
        records = load_records(root)
        export_records(root, records)
        ids = {r["id"] for r in records}
        dois = {normalized_doi(r) for r in records if normalized_doi(r)}
        hashes = {r["sha256"] for r in records}
        stats = Counter()
        try:
            if len(records) < args.limit:
                for article in candidates(client, query, args.max_pages):
                    pmcid = article.get("pmcid", "")
                    license_name = accepted_license(article.get("license"))
                    species, specialties = classify(article.get("title", "") + " " + article.get("abstractText", ""))
                    if (not re.fullmatch(r"PMC\d+", pmcid) or not license_name or not species
                            or (args.species != "all" and args.species not in species)):
                        stats["filtered"] += 1
                        continue
                    if document_format == "xml" and not classify(article.get("title", ""))[0]:
                        stats["filtered"] += 1
                        continue
                    doi = normalized_doi(article)
                    if pmcid in ids or (doi and doi in dois):
                        stats["duplicates"] += 1
                        continue
                    try:
                        if document_format == "xml":
                            data, pdf_url = download_xml(client, pmcid)
                        else:
                            data, pdf_url = download_pdf(client, pdf_urls(article))
                        sha = digest(data)
                        if sha in hashes:
                            stats["duplicates"] += 1
                            continue
                        if document_format == "xml":
                            extracted = parse_xml(data, pmcid, accepted_license)
                            pages, text = [], extracted["text"]
                        else:
                            pages = extract_pages(data)
                            text = "\n\n".join(f"--- Página {p['page']} ---\n{p['text']}" for p in pages)
                        record = {
                            "id": pmcid, "title": article.get("title"), "authors": article.get("authorString"),
                            "doi": doi or None, "pmid": article.get("pmid"),
                            "journal": article.get("journalInfo", {}).get("journal", {}).get("title"),
                            "year": article.get("pubYear"), "license": license_name,
                            "license_raw": article.get("license"), "license_source": "Europe PMC core metadata",
                            "language": article.get("language"), "abstract": article.get("abstractText"),
                            "species": species, "specialties": specialties,
                            "document_type": "published_case_report_candidate",
                            "publication_types": article.get("pubTypeList", {}).get("pubType", []),
                            "source_url": f"https://europepmc.org/articles/{pmcid}", "pdf_url": pdf_url,
                            "pdf_file": f"pdfs/{pmcid}.pdf", "text_file": f"texts/{pmcid}.txt",
                            "page_count": len(pages), "characters": sum(len(p["text"]) for p in pages),
                            "sha256": sha, "text_sha256": digest(text.encode("utf-8")),
                            "classification_method": "title_abstract_keywords", "manual_validation": False,
                            "extraction_status": "needs_ocr" if any(p["needs_ocr"] for p in pages) else "needs_review",
                            "extraction_method": "PyMuPDF page.get_text(sort=True)",
                            "extractor_version": "1.0", "pymupdf_version": pymupdf.VersionBind,
                            "retrieved_at": datetime.now(timezone.utc).isoformat(), "query": query,
                            "supplements_included": False, "pages": pages, "text": text,
                        }
                        if document_format == "xml":
                            record.update(extracted)
                            record.update({"original_file": f"originals/{pmcid}.xml", "original_format": "xml",
                                           "original_url": pdf_url, "pdf_file": None, "pdf_url": None,
                                           "characters": len(text), "page_count": None,
                                           "extraction_method": "JATS XML full text", "extractor_version": "1.1",
                                           "html_file": f"html/{pmcid}.html"})
                            html = reading_html(record["title"], text)
                            record["html_sha256"] = digest(html.encode("utf-8"))
                            atomic_write(root / record["html_file"], html)
                        atomic_write(root / record.get("original_file", record["pdf_file"]), data)
                        atomic_write(root / record["text_file"], text)
                        # Commit del documento: un fallo anterior deja artefactos recuperables, no un registro válido.
                        atomic_write(root / "records" / f"{pmcid}.json", json.dumps(record, ensure_ascii=False))
                        records.append(record)
                        ids.add(pmcid)
                        if doi:
                            dois.add(doi)
                        hashes.add(sha)
                        export_records(root, records)
                        stats["added"] += 1
                        print(f"[{len(records)}/{args.limit}] {pmcid} · {record['extraction_status']}", flush=True)
                    except (requests.RequestException, ValueError, RuntimeError) as exc:
                        stats["failed"] += 1
                        logging.warning("%s: %s", pmcid, exc)
                        print(f"Documento no disponible: {pmcid} (ver errors.log)", flush=True)
                        if stats["failed"] >= getattr(args, "max_failures", 20):
                            print("Límite de fallos alcanzado; la colección se puede reanudar.", flush=True)
                            break
                    time.sleep(0.2)
                    if len(records) >= args.limit:
                        break
        finally:
            report = {"target": args.limit, "total": len(records), "complete": len(records) >= args.limit,
                      "query": query, "counts": dict(stats), "max_pages": args.max_pages,
                      "finished_at": datetime.now(timezone.utc).isoformat()}
            atomic_write(root / "last_run.json", json.dumps(report, ensure_ascii=False, indent=2))
            print(json.dumps(report, ensure_ascii=False), flush=True)
        return 0 if len(records) >= args.limit else 2


def positive(value):
    result = int(value)
    if result < 1:
        raise argparse.ArgumentTypeError("Debe ser mayor que cero")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--format", choices=["pdf", "xml"], default="pdf")
    parser.add_argument("--limit", type=positive, default=50, help="Total deseado, no número de nuevas descargas")
    parser.add_argument("--species", choices=["all", "dog", "cat"], default="all")
    parser.add_argument("--keyword", default="")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--max-pages", type=positive, default=100, help="Máximo de páginas de búsqueda por ejecución")
    parser.add_argument("--max-failures", type=positive, default=20, help="Detener tras este número de descargas fallidas")
    args = parser.parse_args()
    try:
        with session() as client:
            return collect(args, client)
    except (requests.RequestException, OSError, ValueError, RuntimeError) as exc:
        print(f"Extracción interrumpida: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

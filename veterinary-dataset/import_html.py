"""Importa HTML locales con metadatos explícitos, sin ejecutar scripts ni descargar recursos."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
from urllib.parse import urlparse

from extractor import (DEFAULT_OUTPUT, accepted_license, atomic_write, classify, dataset_lock,
                       digest, export_records, load_records, normalized_doi)
from fulltext import parse_html, reading_html


def import_folder(folder, output):
    count = 0
    with dataset_lock(output):
        for directory in ('originals', 'texts', 'html', 'records'):
            (output / directory).mkdir(exist_ok=True)
        records = load_records(output)
        for path in sorted(folder.iterdir()):
            if path.suffix.lower() not in {'.html', '.htm'} or not path.is_file():
                continue
            metadata = json.loads(path.with_suffix('.json').read_text(encoding='utf-8'))
            identifier = metadata.get('id', '')
            license_name = accepted_license(metadata.get('license'))
            if not re.fullmatch(r'PMC\d+', identifier) or not license_name or not metadata.get('title'):
                raise ValueError(f'{path.name}: requiere id PMCID, title y license CC BY/CC0')
            if urlparse(metadata.get('source_url', '')).scheme != 'https':
                raise ValueError(f'{path.name}: requiere source_url HTTPS del artículo')
            data = path.read_bytes()
            sha = digest(data)
            doi = normalized_doi(metadata)
            if any(r['id'] == identifier or r['sha256'] == sha or
                   (doi and normalized_doi(r) == doi) for r in records):
                continue
            extracted = parse_html(data)
            species, specialties = classify(metadata['title'] + ' ' + metadata.get('abstract', ''))
            if not species:
                raise ValueError(f'{path.name}: sin evidencia de perro/gato en título o resumen')
            text = extracted['text']
            html = reading_html(metadata['title'], text)
            record = {key: metadata.get(key) for key in ('title', 'authors', 'journal', 'year', 'abstract', 'language', 'source_url')}
            record.update(extracted)
            record.update({'id': identifier, 'doi': doi or None, 'license': license_name,
                           'license_raw': metadata['license'], 'license_source': 'local sidecar; pending verification',
                           'original_file': f'originals/{identifier}.html', 'original_format': 'html',
                           'text_file': f'texts/{identifier}.txt', 'html_file': f'html/{identifier}.html',
                           'sha256': sha, 'text_sha256': digest(text.encode('utf-8')),
                           'html_sha256': digest(html.encode('utf-8')), 'characters': len(text), 'page_count': None,
                           'species': species, 'specialties': specialties, 'classification_method': 'title_abstract_keywords',
                           'manual_validation': False, 'extraction_status': 'needs_review',
                           'document_type': 'published_case_report_candidate', 'supplements_included': False,
                           'extraction_method': 'BeautifulSoup article text', 'extractor_version': '1.1',
                           'retrieved_at': datetime.now(timezone.utc).isoformat()})
            atomic_write(output / record['original_file'], data)
            atomic_write(output / record['text_file'], text)
            atomic_write(output / record['html_file'], html)
            atomic_write(output / 'records' / f'{identifier}.json', json.dumps(record, ensure_ascii=False))
            records.append(record)
            export_records(output, records)
            count += 1
        export_records(output, records)
    return count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('--output', type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    try:
        print(f'Importados: {import_folder(args.folder.resolve(), args.output.resolve())}')
    except (OSError, ValueError, RuntimeError) as exc:
        parser.exit(1, f'Importación detenida; registros anteriores conservados: {exc}\n')


if __name__ == '__main__':
    main()

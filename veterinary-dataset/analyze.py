"""Cuenta registros; no afirma validación veterinaria del contenido."""
import argparse
from collections import Counter
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parent / "dataset")
    args = parser.parse_args()
    path = args.output / "metadata.json"
    if not path.is_file():
        parser.error("Primero ejecuta extractor.py sobre esta carpeta")
    records = json.loads(path.read_text(encoding="utf-8"))
    result = {"documents": len(records), "pages": sum(r.get("page_count") or 0 for r in records),
              "characters": sum(r["characters"] for r in records),
              "pending_manual_validation": sum(not r["manual_validation"] for r in records)}
    for field in ("species", "specialties", "journal", "year", "license", "extraction_status", "original_format"):
        counter = Counter()
        for record in records:
            value = record.get(field)
            counter.update(value if isinstance(value, list) else [value or "unknown"])
        result[field] = dict(counter)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

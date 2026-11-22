"""Regenera el catálogo desde la selección revisada: python tools/import_catalog.py."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "data" / "catalog_source.json"
TARGET = ROOT / "data" / "catalog.json"


def main():
    data = json.loads(SOURCE.read_text(encoding="utf-8"))
    TARGET.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()

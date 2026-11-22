import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load_catalog():
    raw = (ROOT / "data" / "catalog.json").read_bytes()
    return raw, {item["id"]: item for item in json.loads(raw)["activities"]}

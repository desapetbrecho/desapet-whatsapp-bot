"""Catálogo de produtos lido do arquivo data/products.json."""

import json
from pathlib import Path

DATA_FILE = Path(__file__).resolve().parent.parent / "data" / "products.json"


def load_catalog(path: Path = DATA_FILE) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        return json.load(f)["categories"]


def find_category(catalog: list[dict], category_id: str) -> dict | None:
    return next((c for c in catalog if c["id"] == category_id), None)


def find_product(catalog: list[dict], product_id: str) -> dict | None:
    for category in catalog:
        for product in category["products"]:
            if product["id"] == product_id:
                return product
    return None

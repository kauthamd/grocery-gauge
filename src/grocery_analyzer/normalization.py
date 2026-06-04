from __future__ import annotations

import re


_NOISE_WORDS = {
    "fresh",
    "organic",
    "org",
    "natural",
    "premium",
    "select",
    "brand",
    "bag",
    "pkg",
    "pack",
    "ct",
    "count",
}


def normalize_item_name(value: str) -> str:
    cleaned = value.lower()
    cleaned = re.sub(r"[^a-z0-9\s]", " ", cleaned)
    cleaned = re.sub(r"\b\d+(\.\d+)?\s?(oz|lb|lbs|kg|g|ml|l|ct|count|pk|pack)\b", " ", cleaned)
    words = [word for word in cleaned.split() if word not in _NOISE_WORDS]
    return " ".join(words).strip()


def normalize_unit(value: str | None) -> str | None:
    if not value:
        return None
    unit = value.strip().lower()
    aliases = {
        "lbs": "lb",
        "pound": "lb",
        "pounds": "lb",
        "ounce": "oz",
        "ounces": "oz",
        "grams": "g",
        "gram": "g",
        "kilogram": "kg",
        "kilograms": "kg",
        "liter": "l",
        "liters": "l",
        "litre": "l",
        "litres": "l",
        "milliliter": "ml",
        "milliliters": "ml",
        "each": "each",
        "ea": "each",
        "unit": "each",
    }
    return aliases.get(unit, unit)

from __future__ import annotations

from datetime import date
from typing import Any

from rapidfuzz import fuzz, process

from grocery_analyzer.db import coerce_date, fetch_purchase_rows
from grocery_analyzer.models import SearchResult
from grocery_analyzer.normalization import normalize_item_name, normalize_unit


DEFAULT_MATCH_THRESHOLD = 70


def search_purchases(database_path, query: str, threshold: int = DEFAULT_MATCH_THRESHOLD) -> list[SearchResult]:
    normalized_query = normalize_item_name(query)
    if not normalized_query:
        return []

    rows = fetch_purchase_rows(database_path)
    choices = {str(row["item_id"]): row["normalized_item_name"] for row in rows}
    matches = process.extract(
        normalized_query,
        choices,
        scorer=fuzz.WRatio,
        score_cutoff=threshold,
        limit=None,
    )
    score_by_id = {int(item_id): float(score) for _, score, item_id in matches}
    results = [
        _row_to_result(row, score_by_id[int(row["item_id"])])
        for row in rows
        if int(row["item_id"]) in score_by_id
    ]
    return sorted(
        results,
        key=lambda result: (result.purchase_date or date.min, result.item_id),
        reverse=True,
    )


def latest_and_cheaper_previous(results: list[SearchResult]) -> tuple[SearchResult | None, SearchResult | None]:
    if not results:
        return None, None

    latest = results[0]
    previous = [
        result
        for result in results[1:]
        if _is_before(result.purchase_date, latest.purchase_date)
        and _comparison_price(result, latest) is not None
    ]
    cheaper = [
        result
        for result in previous
        if _is_cheaper(result, latest)
    ]
    if not cheaper:
        return latest, None

    return latest, min(cheaper, key=lambda result: _comparison_price(result, latest))


def comparison_label(current: SearchResult, reference: SearchResult | None = None) -> str:
    if current.unit_price is not None and (
        reference is None or _units_compatible(current.unit, reference.unit)
    ):
        unit = normalize_unit(current.unit) or "unit"
        return f"${current.unit_price:.2f} / {unit}"
    if current.line_price is not None:
        return f"${current.line_price:.2f} line item"
    return "No comparable price"


def _row_to_result(row: dict[str, Any], score: float) -> SearchResult:
    return SearchResult(
        item_id=int(row["item_id"]),
        receipt_id=int(row["receipt_id"]),
        item_name=row["item_name"],
        matched_score=score,
        store_name=row["store_name"],
        purchase_date=coerce_date(row["purchase_date"]),
        quantity=row["quantity"],
        unit=row["unit"],
        line_price=row["line_price"],
        unit_price=row["unit_price"],
    )


def _comparison_price(current: SearchResult, reference: SearchResult) -> float | None:
    if (
        current.unit_price is not None
        and reference.unit_price is not None
        and _units_compatible(current.unit, reference.unit)
    ):
        return current.unit_price
    return current.line_price


def _is_cheaper(candidate: SearchResult, latest: SearchResult) -> bool:
    candidate_price = _comparison_price(candidate, latest)
    latest_price = _comparison_price(latest, candidate)
    return candidate_price is not None and latest_price is not None and candidate_price < latest_price


def _units_compatible(first: str | None, second: str | None) -> bool:
    return normalize_unit(first) == normalize_unit(second) and first is not None and second is not None


def _is_before(first: date | None, second: date | None) -> bool:
    if first is None or second is None:
        return False
    return first < second

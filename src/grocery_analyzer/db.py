from __future__ import annotations

import sqlite3
from collections.abc import Iterable
from contextlib import contextmanager
from datetime import date, datetime
from pathlib import Path
from typing import Any

from grocery_analyzer.models import ParsedReceipt, ParsedReceiptItem
from grocery_analyzer.normalization import normalize_item_name, normalize_unit


SCHEMA = """
CREATE TABLE IF NOT EXISTS receipts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    store_name TEXT,
    purchase_date TEXT,
    original_filename TEXT,
    file_type TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS receipt_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    receipt_id INTEGER NOT NULL,
    item_name TEXT NOT NULL,
    normalized_item_name TEXT NOT NULL,
    quantity REAL,
    unit TEXT,
    line_price REAL,
    unit_price REAL,
    confidence REAL,
    notes TEXT,
    created_at TEXT NOT NULL,
    FOREIGN KEY(receipt_id) REFERENCES receipts(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_receipt_items_normalized
ON receipt_items(normalized_item_name);

CREATE INDEX IF NOT EXISTS idx_receipts_purchase_date
ON receipts(purchase_date);
"""


def init_db(database_path: Path) -> None:
    database_path.parent.mkdir(parents=True, exist_ok=True)
    with connect(database_path) as conn:
        conn.executescript(SCHEMA)
        conn.commit()


@contextmanager
def connect(database_path: Path) -> Iterable[sqlite3.Connection]:
    conn = sqlite3.connect(database_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
    finally:
        conn.close()


def save_receipt(
    database_path: Path,
    receipt: ParsedReceipt,
    original_filename: str,
    file_type: str,
) -> int:
    now = datetime.utcnow().isoformat(timespec="seconds")
    with connect(database_path) as conn:
        cursor = conn.execute(
            """
            INSERT INTO receipts (store_name, purchase_date, original_filename, file_type, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                receipt.store_name,
                receipt.purchase_date.isoformat() if receipt.purchase_date else None,
                original_filename,
                file_type,
                now,
            ),
        )
        receipt_id = int(cursor.lastrowid)
        conn.executemany(
            """
            INSERT INTO receipt_items (
                receipt_id, item_name, normalized_item_name, quantity, unit, line_price,
                unit_price, confidence, notes, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [_item_row(receipt_id, item, now) for item in receipt.items if item.item_name.strip()],
        )
        conn.commit()
        return receipt_id


def _item_row(receipt_id: int, item: ParsedReceiptItem, created_at: str) -> tuple[Any, ...]:
    return (
        receipt_id,
        item.item_name.strip(),
        normalize_item_name(item.item_name),
        item.quantity,
        normalize_unit(item.unit),
        item.line_price,
        item.unit_price,
        item.confidence,
        item.notes,
        created_at,
    )


def fetch_purchase_rows(database_path: Path) -> list[dict[str, Any]]:
    with connect(database_path) as conn:
        rows = conn.execute(
            """
            SELECT
                ri.id AS item_id,
                r.id AS receipt_id,
                r.store_name,
                r.purchase_date,
                r.original_filename,
                ri.item_name,
                ri.normalized_item_name,
                ri.quantity,
                ri.unit,
                ri.line_price,
                ri.unit_price,
                ri.confidence,
                ri.notes
            FROM receipt_items ri
            JOIN receipts r ON r.id = ri.receipt_id
            ORDER BY COALESCE(r.purchase_date, r.created_at) DESC, ri.id DESC
            """
        ).fetchall()
        return [dict(row) for row in rows]


def fetch_receipt_rows(database_path: Path) -> list[dict[str, Any]]:
    with connect(database_path) as conn:
        rows = conn.execute(
            """
            SELECT
                r.id AS receipt_id,
                r.store_name,
                r.purchase_date,
                r.original_filename,
                r.file_type,
                r.created_at,
                COUNT(ri.id) AS item_count,
                COALESCE(SUM(ri.line_price), 0) AS total_spend
            FROM receipts r
            LEFT JOIN receipt_items ri ON ri.receipt_id = r.id
            GROUP BY r.id
            ORDER BY COALESCE(r.purchase_date, r.created_at) DESC, r.id DESC
            """
        ).fetchall()
        return [dict(row) for row in rows]


def fetch_dashboard_summary(database_path: Path) -> dict[str, Any]:
    purchase_rows = fetch_purchase_rows(database_path)
    receipt_rows = fetch_receipt_rows(database_path)
    total_spend = sum(float(row["line_price"] or 0) for row in purchase_rows)
    known_prices = [row for row in purchase_rows if row["line_price"] is not None]
    return {
        "receipt_count": len(receipt_rows),
        "item_count": len(purchase_rows),
        "total_spend": total_spend,
        "average_item_price": total_spend / len(known_prices) if known_prices else 0,
        "store_count": len({row["store_name"] for row in purchase_rows if row["store_name"]}),
        "purchase_rows": purchase_rows,
        "receipt_rows": receipt_rows,
    }


def coerce_date(value: str | date | None) -> date | None:
    if isinstance(value, date):
        return value
    if not value:
        return None
    return date.fromisoformat(value)

from __future__ import annotations

import base64
import json
from datetime import date
from typing import Any

from openai import OpenAI

from grocery_analyzer.models import ParsedReceipt


SUPPORTED_IMAGE_TYPES = {"image/png", "image/jpeg", "image/webp", "image/gif"}
SUPPORTED_PDF_TYPES = {"application/pdf"}


class ReceiptParserError(RuntimeError):
    pass


RECEIPT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "store_name": {"type": ["string", "null"]},
        "purchase_date": {"type": ["string", "null"], "format": "date"},
        "currency": {"type": "string"},
        "items": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "item_name": {"type": "string"},
                    "quantity": {"type": ["number", "null"]},
                    "unit": {"type": ["string", "null"]},
                    "line_price": {"type": ["number", "null"]},
                    "unit_price": {"type": ["number", "null"]},
                    "confidence": {"type": "number", "minimum": 0, "maximum": 1},
                    "notes": {"type": ["string", "null"]},
                },
                "required": [
                    "item_name",
                    "quantity",
                    "unit",
                    "line_price",
                    "unit_price",
                    "confidence",
                    "notes",
                ],
            },
        },
        "notes": {"type": ["string", "null"]},
    },
    "required": ["store_name", "purchase_date", "currency", "items", "notes"],
}


def parse_receipt_with_openai(
    *,
    file_bytes: bytes,
    filename: str,
    mime_type: str,
    api_key: str,
    model: str,
) -> ParsedReceipt:
    if not api_key:
        raise ReceiptParserError("OPENAI_API_KEY is not configured.")

    content = [_file_content(file_bytes=file_bytes, filename=filename, mime_type=mime_type)]
    content.append(
        {
            "type": "input_text",
            "text": (
                "Extract this grocery receipt into structured data. "
                "Return only real grocery/product line items, not subtotal, tax, savings, payment, "
                "loyalty, balance, or receipt metadata lines. Infer unit_price only when quantity "
                "and unit are clear. If a field is uncertain, leave it null and add a short note. "
                f"Use today's date only as context for ambiguous dates: {date.today().isoformat()}."
            ),
        }
    )

    client = OpenAI(api_key=api_key)
    response = client.responses.create(
        model=model,
        input=[
            {
                "role": "user",
                "content": content,
            }
        ],
        text={
            "format": {
                "type": "json_schema",
                "name": "grocery_receipt",
                "schema": RECEIPT_SCHEMA,
                "strict": True,
            }
        },
    )

    try:
        payload = json.loads(response.output_text)
        return ParsedReceipt.model_validate(payload)
    except Exception as exc:
        raise ReceiptParserError(f"Could not parse OpenAI response as receipt data: {exc}") from exc


def _file_content(*, file_bytes: bytes, filename: str, mime_type: str) -> dict[str, Any]:
    encoded = base64.b64encode(file_bytes).decode("ascii")
    if mime_type in SUPPORTED_PDF_TYPES or filename.lower().endswith(".pdf"):
        return {
            "type": "input_file",
            "filename": filename,
            "file_data": f"data:application/pdf;base64,{encoded}",
        }
    if mime_type in SUPPORTED_IMAGE_TYPES:
        return {
            "type": "input_image",
            "image_url": f"data:{mime_type};base64,{encoded}",
        }
    raise ReceiptParserError(f"Unsupported receipt file type: {mime_type or filename}")

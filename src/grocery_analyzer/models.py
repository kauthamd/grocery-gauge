from datetime import date

from pydantic import BaseModel, Field


class ParsedReceiptItem(BaseModel):
    item_name: str = Field(description="The grocery item name as shown or inferred from the receipt.")
    quantity: float | None = Field(default=None, description="Quantity purchased, if inferable.")
    unit: str | None = Field(default=None, description="Unit such as each, oz, lb, kg, g, l, ml.")
    line_price: float | None = Field(default=None, description="Total price for this receipt line.")
    unit_price: float | None = Field(default=None, description="Price per unit, if inferable.")
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    notes: str | None = None


class ParsedReceipt(BaseModel):
    store_name: str | None = None
    purchase_date: date | None = None
    currency: str = "USD"
    items: list[ParsedReceiptItem] = Field(default_factory=list)
    notes: str | None = None


class SearchResult(BaseModel):
    item_id: int
    receipt_id: int
    item_name: str
    matched_score: float
    store_name: str | None
    purchase_date: date | None
    quantity: float | None
    unit: str | None
    line_price: float | None
    unit_price: float | None


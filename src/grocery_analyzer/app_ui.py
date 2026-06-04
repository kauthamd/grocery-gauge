from __future__ import annotations

from datetime import date

import pandas as pd
import streamlit as st

from grocery_analyzer.config import get_settings
from grocery_analyzer.db import (
    fetch_dashboard_summary,
    fetch_purchase_rows,
    init_db,
    save_receipt,
)
from grocery_analyzer.models import ParsedReceipt, ParsedReceiptItem
from grocery_analyzer.receipt_parser import ReceiptParserError, parse_receipt_with_openai
from grocery_analyzer.search import comparison_label, latest_and_cheaper_previous, search_purchases


APP_NAME = "GroceryGauge"
APP_SUBTITLE = "Personal grocery price tracking from your receipts"


def main() -> None:
    st.set_page_config(page_title=APP_NAME, page_icon="GG", layout="wide")
    _apply_styles()

    settings = get_settings()
    init_db(settings.database_path)

    _render_header()

    home_tab, dashboard_tab, history_tab = st.tabs(["Home", "Dashboard", "Purchase Data"])
    with home_tab:
        _render_home_tab(settings)
    with dashboard_tab:
        _render_dashboard_tab(settings)
    with history_tab:
        _render_history_tab(settings)


def _apply_styles() -> None:
    st.markdown(
        """
        <style>
            .stApp {
                background:
                    radial-gradient(circle at top left, rgba(46, 125, 50, 0.12), transparent 30%),
                    linear-gradient(180deg, #f7faf4 0%, #eef4ec 100%);
                color: #1f2a24;
            }
            [data-testid="stHeader"] {
                background: rgba(247, 250, 244, 0.84);
                backdrop-filter: blur(8px);
            }
            h1, h2, h3 {
                color: #173b2b;
                letter-spacing: 0;
            }
            div[data-testid="stMetric"] {
                background: #ffffff;
                border: 1px solid #dce8d8;
                border-radius: 8px;
                padding: 14px 16px;
                box-shadow: 0 8px 20px rgba(36, 64, 45, 0.06);
            }
            div[data-testid="stMetric"] label {
                color: #52665a;
            }
            .app-hero {
                padding: 18px 0 10px;
                border-bottom: 1px solid rgba(46, 85, 58, 0.14);
                margin-bottom: 18px;
            }
            .app-title {
                font-size: 2.25rem;
                line-height: 1.1;
                font-weight: 750;
                color: #173b2b;
                margin: 0;
            }
            .app-subtitle {
                margin-top: 6px;
                color: #52665a;
                font-size: 1.02rem;
            }
            .section-card {
                background: #ffffff;
                border: 1px solid #dce8d8;
                border-radius: 8px;
                padding: 18px;
                box-shadow: 0 10px 26px rgba(36, 64, 45, 0.07);
            }
            .result-banner {
                background: #173b2b;
                color: #f7fff5;
                border-radius: 8px;
                padding: 16px 18px;
                margin: 10px 0 16px;
            }
            .result-banner strong {
                color: #d7f2a3;
            }
            .muted {
                color: #66766c;
            }
            .stButton > button {
                border-radius: 8px;
                font-weight: 650;
            }
            .stTabs [data-baseweb="tab-list"] {
                gap: 8px;
                background: rgba(255, 255, 255, 0.72);
                border: 1px solid #d4e2cf;
                border-radius: 8px;
                padding: 6px;
                box-shadow: 0 6px 18px rgba(36, 64, 45, 0.05);
            }
            .stTabs [data-baseweb="tab"] {
                border: 1px solid transparent;
                border-radius: 7px;
                color: #355141;
                padding: 8px 18px;
                background: transparent;
            }
            .stTabs [aria-selected="true"] {
                background: #ffffff;
                border-color: #b8d2af;
                color: #173b2b;
                box-shadow: 0 4px 12px rgba(36, 64, 45, 0.08);
            }
            .stTabs [data-baseweb="tab-panel"] {
                border: 1px solid #dce8d8;
                border-top: 0;
                border-radius: 0 0 8px 8px;
                padding: 18px 2px 0;
            }
        </style>
        """,
        unsafe_allow_html=True,
    )


def _render_header() -> None:
    st.markdown(
        f"""
        <div class="app-hero">
            <div class="app-title">{APP_NAME}</div>
            <div class="app-subtitle">{APP_SUBTITLE}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _render_home_tab(settings) -> None:
    search_col, upload_col = st.columns([1.65, 1], gap="large")
    with search_col:
        _render_search_panel(settings)
    with upload_col:
        _render_compact_upload_panel(settings)

    parsed_receipt = st.session_state.get("parsed_receipt")
    if parsed_receipt:
        st.divider()
        _render_review_editor(settings, parsed_receipt)


def _render_search_panel(settings) -> None:
    st.markdown('<div class="section-card">', unsafe_allow_html=True)
    st.subheader("Find the price you paid")
    query = st.text_input(
        "Search grocery item",
        placeholder="Try milk, apples, rice, eggs...",
        label_visibility="collapsed",
    )
    if not query:
        st.caption("Search an item to see your latest purchase, store, price, and best earlier price.")
        st.markdown("</div>", unsafe_allow_html=True)
        return

    results = search_purchases(settings.database_path, query)
    latest, cheaper = latest_and_cheaper_previous(results)
    if latest is None:
        st.warning("No matching purchases found.")
        st.markdown("</div>", unsafe_allow_html=True)
        return

    _render_latest_purchase(latest, cheaper)
    with st.expander("Matching purchase history", expanded=True):
        st.dataframe(_search_results_dataframe(results), use_container_width=True, hide_index=True)
    st.markdown("</div>", unsafe_allow_html=True)


def _render_latest_purchase(latest, cheaper) -> None:
    st.markdown(
        f"""
        <div class="result-banner">
            Latest match: <strong>{latest.item_name}</strong> from
            <strong>{latest.store_name or "Unknown store"}</strong>
        </div>
        """,
        unsafe_allow_html=True,
    )
    cols = st.columns(4)
    cols[0].metric("Purchase date", latest.purchase_date.isoformat() if latest.purchase_date else "Unknown")
    cols[1].metric("Latest price", comparison_label(latest))
    cols[2].metric("Store", latest.store_name or "Unknown")
    cols[3].metric("Match", f"{latest.matched_score:.0f}%")

    if cheaper:
        st.success(
            "Best earlier price: "
            f"{comparison_label(cheaper, latest)} for {cheaper.item_name} at "
            f"{cheaper.store_name or 'Unknown'} on "
            f"{cheaper.purchase_date.isoformat() if cheaper.purchase_date else 'Unknown'}."
        )
    else:
        st.info("No cheaper earlier comparable purchase found yet.")


def _render_compact_upload_panel(settings) -> None:
    st.markdown('<div class="section-card">', unsafe_allow_html=True)
    st.subheader("Add a receipt")
    st.caption("Upload a new receipt when you want fresher price history.")
    uploaded_file = st.file_uploader(
        "Receipt image or PDF",
        type=["png", "jpg", "jpeg", "webp", "gif", "pdf"],
        label_visibility="collapsed",
    )

    if uploaded_file is None:
        st.markdown('<p class="muted">Supports images and PDFs.</p>', unsafe_allow_html=True)
        st.markdown("</div>", unsafe_allow_html=True)
        return

    st.caption(f"{uploaded_file.name} - {uploaded_file.type or 'unknown type'}")
    if st.button("Parse receipt", type="primary", use_container_width=True):
        with st.spinner("Reading receipt with OpenAI vision..."):
            try:
                parsed = parse_receipt_with_openai(
                    file_bytes=uploaded_file.getvalue(),
                    filename=uploaded_file.name,
                    mime_type=uploaded_file.type,
                    api_key=settings.openai_api_key,
                    model=settings.openai_model,
                )
                st.session_state["parsed_receipt"] = parsed
                st.session_state["parsed_receipt_filename"] = uploaded_file.name
                st.session_state["parsed_receipt_type"] = uploaded_file.type
                st.success("Parsed. Review the receipt below before saving.")
            except ReceiptParserError as exc:
                st.error(str(exc))
    st.markdown("</div>", unsafe_allow_html=True)


def _render_review_editor(settings, receipt: ParsedReceipt) -> None:
    st.subheader("Review parsed receipt")
    meta_col1, meta_col2 = st.columns(2)
    with meta_col1:
        store_name = st.text_input("Store", value=receipt.store_name or "")
    with meta_col2:
        purchase_date = st.date_input("Purchase date", value=receipt.purchase_date or date.today())

    edited = st.data_editor(
        _receipt_to_dataframe(receipt),
        num_rows="dynamic",
        use_container_width=True,
        column_config={
            "item_name": st.column_config.TextColumn("Item", required=True),
            "quantity": st.column_config.NumberColumn("Quantity", min_value=0.0),
            "unit": st.column_config.TextColumn("Unit"),
            "line_price": st.column_config.NumberColumn("Line price", min_value=0.0, format="$%.2f"),
            "unit_price": st.column_config.NumberColumn("Unit price", min_value=0.0, format="$%.2f"),
            "confidence": st.column_config.NumberColumn("Confidence", min_value=0.0, max_value=1.0),
            "notes": st.column_config.TextColumn("Notes"),
        },
        hide_index=True,
    )

    save_col, clear_col = st.columns([1, 1])
    with save_col:
        if st.button("Save reviewed receipt", type="primary", use_container_width=True):
            reviewed = _dataframe_to_receipt(edited, store_name, purchase_date)
            if not reviewed.items:
                st.error("Add at least one grocery item before saving.")
                return

            receipt_id = save_receipt(
                settings.database_path,
                reviewed,
                st.session_state.get("parsed_receipt_filename", ""),
                st.session_state.get("parsed_receipt_type", ""),
            )
            st.session_state.pop("parsed_receipt", None)
            st.success(f"Saved receipt #{receipt_id}.")
    with clear_col:
        if st.button("Clear parsed receipt", use_container_width=True):
            st.session_state.pop("parsed_receipt", None)
            st.rerun()


def _render_dashboard_tab(settings) -> None:
    summary = fetch_dashboard_summary(settings.database_path)
    purchase_df = pd.DataFrame(summary["purchase_rows"])
    receipt_df = pd.DataFrame(summary["receipt_rows"])

    if purchase_df.empty:
        st.info("Upload and save receipts to populate your grocery dashboard.")
        return

    st.subheader("Grocery analytics")
    metric_cols = st.columns(5)
    metric_cols[0].metric("Total spend", _format_currency(summary["total_spend"]))
    metric_cols[1].metric("Receipts", f"{summary['receipt_count']:,}")
    metric_cols[2].metric("Tracked items", f"{summary['item_count']:,}")
    metric_cols[3].metric("Stores", f"{summary['store_count']:,}")
    metric_cols[4].metric("Avg item price", _format_currency(summary["average_item_price"]))

    purchase_df["line_price"] = pd.to_numeric(purchase_df["line_price"], errors="coerce").fillna(0)
    purchase_df["purchase_date"] = pd.to_datetime(purchase_df["purchase_date"], errors="coerce")

    spend_col, store_col = st.columns(2, gap="large")
    with spend_col:
        st.markdown("#### Spend over time")
        spend_over_time = (
            purchase_df.dropna(subset=["purchase_date"])
            .groupby(pd.Grouper(key="purchase_date", freq="D"))["line_price"]
            .sum()
            .reset_index()
        )
        if spend_over_time.empty:
            st.caption("No dated purchases yet.")
        else:
            st.line_chart(spend_over_time, x="purchase_date", y="line_price", height=280)

    with store_col:
        st.markdown("#### Spend by store")
        by_store = (
            purchase_df.assign(store_name=purchase_df["store_name"].fillna("Unknown"))
            .groupby("store_name")["line_price"]
            .sum()
            .sort_values(ascending=False)
            .head(10)
        )
        st.bar_chart(by_store, height=280)

    item_col, price_col = st.columns(2, gap="large")
    with item_col:
        st.markdown("#### Top items by spend")
        top_items = (
            purchase_df.groupby("item_name")["line_price"]
            .sum()
            .sort_values(ascending=False)
            .head(10)
            .reset_index()
        )
        st.dataframe(
            _format_money_columns(top_items, ["line_price"]).rename(
                columns={"item_name": "Item", "line_price": "Total spend"}
            ),
            use_container_width=True,
            hide_index=True,
        )

    with price_col:
        st.markdown("#### Best observed unit prices")
        unit_df = purchase_df.dropna(subset=["unit_price"]).copy()
        if unit_df.empty:
            st.caption("No unit prices are available yet.")
        else:
            unit_df["unit_price"] = pd.to_numeric(unit_df["unit_price"], errors="coerce")
            best_prices = (
                unit_df.sort_values("unit_price")
                .loc[:, ["item_name", "store_name", "purchase_date", "unit", "unit_price"]]
                .head(10)
            )
            st.dataframe(
                _format_money_columns(best_prices, ["unit_price"]).rename(
                    columns={
                        "item_name": "Item",
                        "store_name": "Store",
                        "purchase_date": "Date",
                        "unit": "Unit",
                        "unit_price": "Unit price",
                    }
                ),
                use_container_width=True,
                hide_index=True,
            )

    st.markdown("#### Recent receipts")
    if receipt_df.empty:
        st.caption("No receipts saved yet.")
    else:
        recent_receipts = receipt_df[
            ["receipt_id", "store_name", "purchase_date", "item_count", "total_spend"]
        ].head(8)
        st.dataframe(
            _format_money_columns(recent_receipts, ["total_spend"]).rename(
                columns={
                    "receipt_id": "Receipt",
                    "store_name": "Store",
                    "purchase_date": "Date",
                    "item_count": "Items",
                    "total_spend": "Total",
                }
            ),
            use_container_width=True,
            hide_index=True,
        )


def _render_history_tab(settings) -> None:
    rows = fetch_purchase_rows(settings.database_path)
    if not rows:
        st.info("No saved purchases yet.")
        return
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)


def _receipt_to_dataframe(receipt: ParsedReceipt) -> pd.DataFrame:
    rows = [item.model_dump() for item in receipt.items]
    if not rows:
        rows = [
            {
                "item_name": "",
                "quantity": None,
                "unit": None,
                "line_price": None,
                "unit_price": None,
                "confidence": 0.0,
                "notes": None,
            }
        ]
    return pd.DataFrame(rows)


def _dataframe_to_receipt(df: pd.DataFrame, store_name: str, purchase_date: date) -> ParsedReceipt:
    items: list[ParsedReceiptItem] = []
    for row in df.to_dict(orient="records"):
        item_name = str(row.get("item_name") or "").strip()
        if not item_name:
            continue
        items.append(
            ParsedReceiptItem(
                item_name=item_name,
                quantity=_optional_float(row.get("quantity")),
                unit=_optional_str(row.get("unit")),
                line_price=_optional_float(row.get("line_price")),
                unit_price=_optional_float(row.get("unit_price")),
                confidence=_optional_float(row.get("confidence")) or 0.0,
                notes=_optional_str(row.get("notes")),
            )
        )
    return ParsedReceipt(
        store_name=store_name.strip() or None,
        purchase_date=purchase_date,
        items=items,
    )


def _search_results_dataframe(results) -> pd.DataFrame:
    rows = []
    for result in results:
        rows.append(
            {
                "Item": result.item_name,
                "Store": result.store_name or "Unknown",
                "Date": result.purchase_date.isoformat() if result.purchase_date else "Unknown",
                "Quantity": result.quantity,
                "Unit": result.unit,
                "Line price": _format_currency(result.line_price),
                "Unit price": _format_currency(result.unit_price),
                "Match": f"{result.matched_score:.0f}%",
            }
        )
    return pd.DataFrame(rows)


def _format_money_columns(df: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    formatted = df.copy()
    for column in columns:
        if column in formatted.columns:
            formatted[column] = formatted[column].apply(_format_currency)
    return formatted


def _format_currency(value) -> str:
    if value is None or pd.isna(value):
        return "-"
    return f"${float(value):,.2f}"


def _optional_float(value) -> float | None:
    if value is None or pd.isna(value) or value == "":
        return None
    return float(value)


def _optional_str(value) -> str | None:
    if value is None or pd.isna(value):
        return None
    text = str(value).strip()
    return text or None

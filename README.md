# GroceryGauge

Personal grocery price tracking from your receipts.

GroceryGauge is a local Streamlit app for uploading grocery receipts, reviewing AI-extracted line items, searching historical prices, and viewing high-level purchase analytics. It is designed for personal use: your receipt history is stored locally in SQLite, while receipt parsing uses the OpenAI API.

## Features

- Upload receipt images or PDFs.
- Parse receipt data with OpenAI vision and structured outputs.
- Review and edit parsed items before saving.
- Store grocery purchase history locally in SQLite.
- Search grocery items with flexible matching.
- See the last purchase date, store, and price for an item.
- Compare against cheaper earlier purchases when available.
- View dashboard metrics for total spend, stores, top items, best observed unit prices, spend over time, and recent receipts.

## Technology

- Python 3.11+
- Streamlit for the web UI
- SQLite for local data storage
- OpenAI API for receipt image/PDF parsing
- uv for Python package and environment management
- pandas for analytics tables
- rapidfuzz for flexible item search

## Prerequisites

Install these before running the app:

- Git
- Python 3.11 or newer, or allow `uv` to install a managed Python
- `uv`
- An OpenAI API key

Install `uv` if needed:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

Then restart your terminal or add `uv` to your shell path as instructed by the installer.

## Clone And Setup

```bash
git clone <your-repository-url>
cd groceries_list_analyzer
uv sync
cp .env.example .env
```

Open `.env` and add your OpenAI API key:

```env
OPENAI_API_KEY=your_api_key_here
OPENAI_MODEL=gpt-4.1-mini
DATABASE_PATH=data/grocery.db
```

## Run The App

```bash
uv run streamlit run app.py
```

Streamlit will print a local URL, usually:

```text
http://localhost:8501
```

Open that URL in your browser.

## How To Use

1. Search for an item on the Home page to see prior purchase details.
2. Upload a receipt image or PDF from the Home page.
3. Review and correct parsed receipt items before saving.
4. Re-run searches after saving receipts to compare historical prices.
5. Use the Dashboard tab to inspect spending and price trends.
6. Use the Purchase Data tab to review the raw saved item history.

## Data And Privacy

- Your saved receipt data is stored locally in SQLite at `data/grocery.db` by default.
- `.env` contains secrets and is ignored by Git.
- Local database files under `data/*.db` are ignored by Git.
- Uploaded receipt contents are sent to OpenAI for parsing when you click parse.
- Do not commit `.env`, SQLite database files, logs, or Streamlit secrets.

## Project Structure

```text
.
├── app.py
├── pyproject.toml
├── uv.lock
├── .env.example
├── src/
│   └── grocery_analyzer/
│       ├── app_ui.py
│       ├── config.py
│       ├── db.py
│       ├── models.py
│       ├── normalization.py
│       ├── receipt_parser.py
│       └── search.py
└── data/
    └── grocery.db
```

`data/grocery.db` is created locally when the app runs and should not be committed.

## Development

Run a syntax/import compile check:

```bash
uv run python -m compileall app.py src
```

Run the Streamlit app:

```bash
uv run streamlit run app.py
```

## Troubleshooting

If `uv` is not found, restart your terminal after installing it or ensure its install directory is on your `PATH`.

If receipt parsing fails, confirm:

- `.env` exists.
- `OPENAI_API_KEY` is set.
- The uploaded file is an image or PDF.
- Your OpenAI account has API access for the configured model.

If the app starts but has no data, upload and save at least one reviewed receipt.

# Swing Trading Agent

## Setup

1. Copy `.env.example` to `.env` and fill in your API keys (or use the provided `.env`).
2. Create and activate the virtual environment, install dependencies:

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

## Run

```bash
.venv\Scripts\activate
python verify_setup.py
python main.py
```

The API will be available at http://127.0.0.1:8000.

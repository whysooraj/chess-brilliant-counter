# Web Architecture & Deployment

This branch (`web-architecture`) implements an asynchronous web service interface for the Chess.com Brilliant Counter, powered by **FastAPI** and **Stockfish 18 NNUE**.

## Features

- **FastAPI Backend**: Asynchronous job submission and non-blocking background worker pool.
- **Polling / Real-time Status**: Live progress tracking (`%`, games fetched, candidates screened, deep engine verification).
- **Responsive Web UI**: Tailwind-styled dashboard showing confirmed brilliant moves (`!!`), centipawn advantage, and engine continuations.
- **Dual Scan Modes**:
  - `quick`: Fast recent months scan (~30 seconds).
  - `full`: Complete lifetime archive analysis.

## Running the Web Server

```fish
source .venv/bin/activate.fish
uvicorn web.server:app --host 0.0.0.0 --port 8000 --reload
```

Then visit `http://localhost:8000` in your browser.

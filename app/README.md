# Revenue Forensics Workbench (`app/`)

Local, read-only FastAPI + SQLite + offline vanilla HTML/CSS/JS presentation deck.

## Run
```bash
python -m app
```
Opens on `http://127.0.0.1:8765`. Add `--docs` to enable `/docs`.

## Dependency Status
Verified present in local Python environment:
- `fastapi`, `uvicorn`, `pydantic`, `starlette`
- Frontend: pure vanilla HTML/CSS/JS + inline SVG (`app/static/`), zero npm/CDN/remote fonts/external assets (100% offline).

## Missing Database Behavior
If `outputs/results.sqlite` has not been generated yet, all data endpoints return `HTTP 503` with `{"error": "database_not_ready", "reproduce_command": "python analysis/run_all.py"}` and the frontend displays an honest awaiting-data state with zero fabricated figures.

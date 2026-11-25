# Decisions Log

Append-only record of updates, environment deviations, and direction changes.

## D1 — 2026-11-25 — Workspace initialized without repository data
**Trigger:** Initial Phase 0 reconnaissance found `NexgileProject` empty (no `.git`, `data/`, `dashboards/`, `scripts/`, or `README.md`), followed by user instruction: `"proceed, make sure everything is setup and frontend is crystal clear without any overlaps or false"`.
**What changed in my thinking:** Cannot run Phase 1 data profiling or write `UNDERSTANDING.md` with verified schemas/row counts until the raw dataset and dashboard SQL are provided in `data/`, `dashboards/`, and `scripts/`. Building fake numbers would violate honesty and accuracy rules.
**What I will do now:**
1. Initialize git and create the full reproducible `analysis/` pipeline scaffold (`s00`–`s10`, `run_all.py`), `templates/report.md.tmpl`, `tests/`, and the bonus `app/` (FastAPI + read-only SQLite + futuristic 13-slide offline frontend) with strict awaiting-data empty states (`HTTP 503` + zero fabricated values).
2. Leave `UNDERSTANDING.md` and `REPORT.md` un-fabricated until the real repository data arrives and `python analysis/run_all.py --recon-only` profiles it cleanly (enforcing GATE 1).
**What I will stop doing:** Do not fabricate schemas, metrics, or `UNDERSTANDING.md` / `REPORT.md` claims from memory.
**Effect on numbers/report:** `outputs/results.sqlite` and `outputs/numbers.json` remain ungenerated until raw data is placed in `data/`.
**Confidence / risk:** High confidence in code architecture; schema/column assumptions in `s01`–`s07` must be validated by `s00_recon.py` and GATE 1 once `data/` arrives.

## D2 — 2026-11-25 — DuckDB not installed in local Python 3.14 environment
**Trigger:** Phase 0 check `python -c "import pandas, duckdb"` raised `ModuleNotFoundError: No module named 'duckdb'` on `C:\Python314\python.exe` (Python `3.14.2`). FastAPI (`0.128.3`), Uvicorn (`0.29.0`), Pydantic (`2.12.5`), Starlette (`0.52.1`), `pandas` (`2.3.3`), `numpy` (`2.4.2`), and `sqlite3` (`3.50.4`) are installed.
**What changed in my thinking:** Under the "no `pip install`" rule, we must not install `duckdb` automatically on this machine. However, the graded test environment specifies `pandas` + `duckdb` pre-installed, and `tests/test_no_deps.py` restricts `analysis/` imports to stdlib + `pandas` + `numpy` + `duckdb`.
**What I will do now:** Implement `analysis/db.py` to use `duckdb` cleanly with `memory_limit='2GB'`, `threads=2`, and capped `temp_directory`, while failing with an explicit diagnostic message if `duckdb` is absent at analysis runtime.
**What I will stop doing:** Do not import `polars`, `pyarrow`, or third-party query engines directly inside `analysis/`.
**Effect on numbers/report:** None on logic; running `python analysis/run_all.py` requires an environment with `duckdb` installed (or explicit user approval to install it).
**Confidence / risk:** High.

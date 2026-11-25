# Analysis Pipeline (`analysis/`)

Run all steps from raw files in `data/` with one command:

```bash
python analysis/run_all.py
```

For Phase 1 read-only reconnaissance before `UNDERSTANDING.md` and GATE 1:

```bash
python analysis/run_all.py --recon-only
```

Constraints enforced by design and verified in `tests/test_no_deps.py`:
- Uses only Python standard library (`sqlite3`, `json`, `re`, `math`, etc.), `pandas`, `numpy`, and `duckdb`.
- Queries `data/events/` strictly inside DuckDB with `memory_limit='2GB'`, `threads=2`, and capped `temp_directory`.
- Never imports FastAPI, Uvicorn, Pydantic, or Starlette.

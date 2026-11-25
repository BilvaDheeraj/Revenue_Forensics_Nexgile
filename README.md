# Nexgile System Test Q2 — Revenue Forensics Workbench

Reproducible data-analysis pipeline and read-only **FastAPI + SQLite** interactive presentation workbench for **"Why is revenue down?"** (Q2 → Q3 revenue bridge, onboarding RCT, Europe 15% price increase DiD, and partner referral unit economics).

---

## Project Structure

```text
├── analysis/                  # Reproducible pipeline (stdlib + pandas + numpy + duckdb only)
│   ├── run_all.py             # Single-command runner: python analysis/run_all.py
│   ├── config.py              # Paths, DuckDB limits (2 GB RAM / 2 threads), seeds, bounds
│   ├── db.py                  # Read-only DuckDB views over data/
│   ├── schema_helper.py       # Dynamic column-alias verification against raw files
│   ├── stats_utils.py         # Bootstrap CIs, two-prop z, SRM, SMD, DiD, Kitagawa, rounding
│   ├── s00_recon.py           # Phase 1 read-only profiling (--recon-only)
│   ├── s01_data_quality.py    # Data integrity checks -> outputs/data_quality.json
│   ├── s02_verify_claims.py   # Verify -6.0%, +22%, and 41%->52% across definitions
│   ├── s03_revenue_definition.py
│   ├── s04_bridge.py          # Exact Q2->Q3 bridge with ranges & Unexplained remainder
│   ├── s05_onboarding.py      # Randomized onboarding test (ITT, SRM, balance, scaling)
│   ├── s06_price_europe.py    # Empirical repricing discovery, event study, DiD vs 13.0% BE
│   ├── s07_referrals.py       # Funnel, unit economics net of payouts, partner concentration
│   ├── s08_claims_ledger.py   # Provenance -> outputs/claims_ledger.json
│   ├── s09_numbers.py         # Renders REPORT.md from template -> outputs/numbers.json
│   └── s10_build_sqlite.py    # Builds read-only presentation DB -> outputs/results.sqlite
├── app/                       # Bonus presentation app (FastAPI + SQLite + offline vanilla SPA)
│   ├── __main__.py            # Entry point: python -m app (127.0.0.1:8765)
│   ├── auth_db.py             # Salted PBKDF2-SHA256 user & session store (outputs/app_auth.sqlite)
│   ├── main.py                # FastAPI factory, CSP & cache headers, /, /auth, /workbench
│   ├── db.py                  # Strictly read-only SQLite (?mode=ro, PRAGMA query_only=ON)
│   ├── schemas.py             # Pydantic response models
│   ├── routers/               # Analytics (17 read-only endpoints) + auth endpoints
│   └── static/                # Landing page, Auth portal, and 13-slide Workbench (offline)
├── templates/report.md.tmpl   # Zero hand-typed digits report template
├── tests/                     # stdlib unittest suite (invariants, AST deps, SQLite, API)
├── agent-conversation/        # Conversation export & AGENT_ERRORS_LOG.md
└── DECISIONS.md               # Append-only log of updates & environment decisions
```

---

## Prerequisites

- **Analysis pipeline (`analysis/`):** Python `3.10+`, `pandas`, `numpy`, `duckdb`, and standard library (`sqlite3`).
- **Web application (`app/`):** `fastapi`, `uvicorn`, `pydantic`, `starlette` (already installed in this environment; no npm/Node or external CDN required).

---

## How to Run the Application

### Option A: Preview the Web Application Right Now (Without Raw Data)

If `data/` has not been added yet, the backend starts cleanly and serves the 13-slide presentation workbench in honest awaiting-data mode (`HTTP 503` on unpopulated database queries, zero fabricated metrics):

```bash
python -m app
```

Then open **`http://127.0.0.1:8765`**:
- **`/`** — Landing page (problem brief overview, pipeline status, and links)
- **`/auth`** (`/login`, `/signup`) — Workspace Sign In & Create Account portal
- **`/workbench`** — Interactive 13-slide Revenue Forensics presentation deck

Optional flags:

```bash
python -m app --port 8765 --docs   # Enable interactive OpenAPI UI at /docs
```

**Frontend keyboard shortcuts:** `←` / `→` / `Space` (navigate slides), `1`–`9` (jump to slide), `T` (dark/light theme), `H` (high-contrast palette), `P` (print CEO memo & bridge), `F` (fullscreen), `?` (help overlay), `Esc` (close drawer/modal).

---

### Option B: Full End-to-End Run (Once Raw Dataset Is Placed in `data/`)

1. Place the test repository files (`data/workspaces.parquet`, `data/events/`, `data/subscriptions.csv`, `data/payments.csv`, `data/experiment.csv`, `data/referrals.csv`, `data/support_tickets.csv`, `dashboards/`, `scripts/`) into the project root (ensure `duckdb` is installed in the active Python environment).
2. **Phase 1 Reconnaissance (GATE 1 — before any outcome analysis):**
   ```bash
   python analysis/run_all.py --recon-only
   ```
   Inspect `outputs/recon.json`, `dashboards/`, and `scripts/`, write `UNDERSTANDING.md` in your own words, commit it, and tag `understanding-handed-in`.
3. **Run Full Analysis & Build SQLite Database + Report:**
   ```bash
   python analysis/run_all.py
   ```
   This single command runs `s00`–`s10`, enforces the `<= 2 GB` DuckDB memory limit, writes `outputs/numbers.json`, `outputs/claims_ledger.json`, `outputs/data_quality.json`, `outputs/results.sqlite`, and renders `REPORT.md`.
4. **Launch the Workbench:**
   ```bash
   python -m app
   ```
   Open **`http://127.0.0.1:8765`** to explore all 13 slides backed by `outputs/results.sqlite`.

---

## Verification Tests

Run the full unit test suite (requires zero raw dataset and tests API endpoints against an isolated temporary SQLite fixture):

```bash
python -m unittest discover -s tests -v
```

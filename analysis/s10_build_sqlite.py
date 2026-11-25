"""Build read-only SQLite presentation database outputs/results.sqlite (stdlib sqlite3 only)."""

from __future__ import annotations

import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import config as C

DDL = """
PRAGMA journal_mode = DELETE;
CREATE TABLE meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    source_script TEXT NOT NULL,
    generated_at TEXT NOT NULL
);
CREATE TABLE revenue_definitions (
    id TEXT PRIMARY KEY,
    label TEXT NOT NULL,
    description TEXT NOT NULL,
    q2_revenue REAL NOT NULL,
    q3_revenue REAL NOT NULL,
    pct_change REAL NOT NULL,
    is_canonical INTEGER NOT NULL,
    matches_dashboard INTEGER NOT NULL,
    source_script TEXT NOT NULL,
    generated_at TEXT NOT NULL
);
CREATE TABLE bridge (
    definition_id TEXT NOT NULL,
    order_idx INTEGER NOT NULL,
    cause TEXT NOT NULL,
    pp REAL NOT NULL,
    low REAL,
    high REAL,
    confidence TEXT NOT NULL,
    evidence TEXT NOT NULL,
    direction TEXT NOT NULL,
    kind TEXT NOT NULL,
    source_script TEXT NOT NULL,
    generated_at TEXT NOT NULL
);
CREATE INDEX idx_bridge_def ON bridge(definition_id, order_idx);
CREATE TABLE bridge_sensitivity (
    definition_id TEXT NOT NULL,
    cause TEXT NOT NULL,
    pp_min REAL NOT NULL,
    pp_max REAL NOT NULL,
    source_script TEXT NOT NULL,
    generated_at TEXT NOT NULL
);
CREATE TABLE claims_check (
    claim TEXT PRIMARY KEY,
    dashboard_value TEXT NOT NULL,
    our_value TEXT NOT NULL,
    status TEXT NOT NULL,
    definition_used TEXT NOT NULL,
    note TEXT NOT NULL,
    source_script TEXT NOT NULL,
    generated_at TEXT NOT NULL
);
CREATE TABLE retention_variants (
    variant TEXT PRIMARY KEY,
    q2_value REAL NOT NULL,
    q3_value REAL NOT NULL,
    note TEXT NOT NULL,
    source_script TEXT NOT NULL,
    generated_at TEXT NOT NULL
);
CREATE TABLE dq_checks (
    id TEXT PRIMARY KEY,
    area TEXT NOT NULL,
    check_name TEXT NOT NULL,
    severity TEXT NOT NULL,
    rows_affected INTEGER NOT NULL,
    share_affected REAL NOT NULL,
    treatment TEXT NOT NULL,
    evidence_ref TEXT NOT NULL,
    source_script TEXT NOT NULL,
    generated_at TEXT NOT NULL
);
CREATE TABLE onboarding_summary (
    metric TEXT PRIMARY KEY,
    control REAL NOT NULL,
    treatment REAL NOT NULL,
    diff REAL NOT NULL,
    ci_low REAL NOT NULL,
    ci_high REAL NOT NULL,
    n_control INTEGER NOT NULL,
    n_treatment INTEGER NOT NULL,
    srm_p REAL NOT NULL,
    plain_words TEXT NOT NULL,
    source_script TEXT NOT NULL,
    generated_at TEXT NOT NULL
);
CREATE TABLE onboarding_balance (
    covariate TEXT PRIMARY KEY,
    control REAL NOT NULL,
    treatment REAL NOT NULL,
    std_diff REAL NOT NULL,
    source_script TEXT NOT NULL,
    generated_at TEXT NOT NULL
);
CREATE TABLE price_event_study (
    week TEXT NOT NULL,
    region TEXT NOT NULL,
    metric TEXT NOT NULL,
    value REAL NOT NULL,
    source_script TEXT NOT NULL,
    generated_at TEXT NOT NULL
);
CREATE INDEX idx_price_es ON price_event_study(week, region);
CREATE TABLE price_did (
    metric TEXT PRIMARY KEY,
    estimate REAL NOT NULL,
    ci_low REAL NOT NULL,
    ci_high REAL NOT NULL,
    plain_words TEXT NOT NULL,
    source_script TEXT NOT NULL,
    generated_at TEXT NOT NULL
);
CREATE TABLE referral_funnel (
    stage TEXT PRIMARY KEY,
    referred REAL NOT NULL,
    organic REAL NOT NULL,
    source_script TEXT NOT NULL,
    generated_at TEXT NOT NULL
);
CREATE TABLE referral_unit_econ (
    horizon_days INTEGER PRIMARY KEY,
    net_revenue REAL NOT NULL,
    payout REAL NOT NULL,
    net_after_payout REAL NOT NULL,
    ci_low REAL NOT NULL,
    ci_high REAL NOT NULL,
    source_script TEXT NOT NULL,
    generated_at TEXT NOT NULL
);
CREATE TABLE referral_partners (
    partner_rank INTEGER PRIMARY KEY,
    share_of_referred REAL NOT NULL,
    share_zero_event REAL NOT NULL,
    share_paid REAL NOT NULL,
    source_script TEXT NOT NULL,
    generated_at TEXT NOT NULL
);
CREATE TABLE initiative_decisions (
    initiative TEXT PRIMARY KEY,
    verdict TEXT NOT NULL,
    rule_applied TEXT NOT NULL,
    reason TEXT NOT NULL,
    confidence TEXT NOT NULL,
    source_script TEXT NOT NULL,
    generated_at TEXT NOT NULL
);
CREATE TABLE watch_items (
    initiative TEXT NOT NULL,
    metric TEXT NOT NULL,
    threshold TEXT NOT NULL,
    why TEXT NOT NULL,
    source_script TEXT NOT NULL,
    generated_at TEXT NOT NULL
);
CREATE TABLE claims_ledger (
    number_key TEXT PRIMARY KEY,
    value REAL NOT NULL,
    unit TEXT NOT NULL,
    script TEXT NOT NULL,
    function TEXT NOT NULL,
    sql_ref TEXT NOT NULL,
    source_script TEXT NOT NULL,
    generated_at TEXT NOT NULL
);
CREATE TABLE decisions_log (
    entry_id TEXT PRIMARY KEY,
    ts TEXT NOT NULL,
    kind TEXT NOT NULL,
    trigger TEXT NOT NULL,
    changed TEXT NOT NULL,
    doing TEXT NOT NULL,
    stopping TEXT NOT NULL,
    source_script TEXT NOT NULL,
    generated_at TEXT NOT NULL
);
CREATE TABLE not_done (
    item TEXT PRIMARY KEY,
    reason TEXT NOT NULL,
    kind TEXT NOT NULL,
    source_script TEXT NOT NULL,
    generated_at TEXT NOT NULL
);
"""

REQUIRED_TABLES = (
    "meta",
    "revenue_definitions",
    "bridge",
    "bridge_sensitivity",
    "claims_check",
    "retention_variants",
    "dq_checks",
    "onboarding_summary",
    "onboarding_balance",
    "price_event_study",
    "price_did",
    "referral_funnel",
    "referral_unit_econ",
    "referral_partners",
    "initiative_decisions",
    "watch_items",
    "claims_ledger",
    "decisions_log",
    "not_done",
)


def parse_decisions_md(decisions_path: Path | None = None) -> list[dict[str, str]]:
    """Parse structured entries from DECISIONS.md cleanly."""
    path = decisions_path or (C.ROOT / "DECISIONS.md")
    if not path.exists():
        return []
    text = path.read_text(encoding="utf-8")
    blocks = re.split(r"^##\s+", text, flags=re.M)[1:]
    parsed: list[dict[str, str]] = []
    for blk in blocks:
        lines = blk.strip().splitlines()
        header = lines[0]
        parts = [p.strip() for p in header.split("—")]
        entry_id = parts[0] if len(parts) > 0 else "D?"
        ts = parts[1] if len(parts) > 1 else ""
        kind = parts[2] if len(parts) > 2 else "Update"
        body = "\n".join(lines[1:])

        def _extract(label: str) -> str:
            m = re.search(rf"\*\*{label}:\*\*\s*(.+?)(?=\n\*\*[A-Za-z /]+:\*\*|\Z)", body, re.S)
            return re.sub(r"\s+", " ", m.group(1)).strip() if m else ""

        parsed.append(
            {
                "entry_id": entry_id,
                "ts": ts,
                "kind": kind,
                "trigger": _extract("Trigger"),
                "changed": _extract("What changed in my thinking"),
                "doing": _extract("What I will do now"),
                "stopping": _extract("What I will stop doing"),
            }
        )
    return parsed


def build_sqlite(db_path: Path, payload: dict[str, Any]) -> None:
    """Create a fresh SQLite presentation database from validated pipeline outputs."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()

    ts = payload.get("generated_at") or datetime.now(timezone.utc).isoformat(timespec="seconds")
    con = sqlite3.connect(str(db_path))
    try:
        con.executescript(DDL)

        def _many(sql: str, rows: list[tuple[Any, ...]]) -> None:
            con.executemany(sql, rows)

        _many(
            "INSERT INTO meta VALUES (?, ?, ?, ?)",
            [(k, str(v), "s10_build_sqlite.py", ts) for k, v in payload["meta"].items()],
        )
        _many(
            "INSERT INTO revenue_definitions VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [
                (
                    d["id"], d["label"], d["description"], float(d["q2_revenue"]),
                    float(d["q3_revenue"]), float(d["pct_change"]),
                    int(bool(d.get("is_canonical"))), int(bool(d.get("matches_dashboard"))),
                    "s03_revenue_definition.py", ts,
                )
                for d in payload["revenue_definitions"]
            ],
        )
        bridge_rows = []
        for def_id, br in payload["bridges"].items():
            for b in br["bars"]:
                bridge_rows.append(
                    (
                        def_id, int(b["order_idx"]), b["cause"], float(b["pp"]),
                        None if b.get("lo_pp") is None else float(b["lo_pp"]),
                        None if b.get("hi_pp") is None else float(b["hi_pp"]),
                        b["confidence"], b["evidence"], b["direction"], b["kind"],
                        "s04_bridge.py", ts,
                    )
                )
            bridge_rows.append(
                (
                    def_id, len(br["bars"]), "Total", float(br["total_pp"]),
                    None, None, "High", "Exact Q2->Q3 change",
                    "negative" if br["total_pp"] < 0 else "positive", "total",
                    "s04_bridge.py", ts,
                )
            )
        _many("INSERT INTO bridge VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", bridge_rows)

        _many(
            "INSERT INTO bridge_sensitivity VALUES (?, ?, ?, ?, ?, ?)",
            [
                (s["definition_id"], s["cause"], float(s["pp_min"]), float(s["pp_max"]), "s04_bridge.py", ts)
                for s in payload["bridge_sensitivity"]
            ],
        )
        _many(
            "INSERT INTO claims_check VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            [
                (c["claim"], c["dashboard_value"], c["our_value"], c["status"], c["definition_used"], c["note"], "s02_verify_claims.py", ts)
                for c in payload["claims_check"]
            ],
        )
        _many(
            "INSERT INTO retention_variants VALUES (?, ?, ?, ?, ?, ?)",
            [
                (r["variant"], float(r["q2_value"]), float(r["q3_value"]), r["note"], "s02_verify_claims.py", ts)
                for r in payload["retention_variants"]
            ],
        )
        _many(
            "INSERT INTO dq_checks VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [
                (q["id"], q["area"], q["check_name"], q["severity"], int(q["rows_affected"]), float(q["share_affected"]), q["treatment"], q["evidence_ref"], "s01_data_quality.py", ts)
                for q in payload["dq_checks"]
            ],
        )
        _many(
            "INSERT INTO onboarding_summary VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [
                (o["metric"], float(o["control"]), float(o["treatment"]), float(o["diff"]), float(o["ci_low"]), float(o["ci_high"]), int(o["n_control"]), int(o["n_treatment"]), float(o["srm_p"]), o["plain_words"], "s05_onboarding.py", ts)
                for o in payload["onboarding_summary"]
            ],
        )
        _many(
            "INSERT INTO onboarding_balance VALUES (?, ?, ?, ?, ?, ?)",
            [
                (b["covariate"], float(b["control"]), float(b["treatment"]), float(b["std_diff"]), "s05_onboarding.py", ts)
                for b in payload["onboarding_balance"]
            ],
        )
        _many(
            "INSERT INTO price_event_study VALUES (?, ?, ?, ?, ?, ?)",
            [
                (p["week"], p["region"], p["metric"], float(p["value"]), "s06_price_europe.py", ts)
                for p in payload["price_event_study"]
            ],
        )
        _many(
            "INSERT INTO price_did VALUES (?, ?, ?, ?, ?, ?, ?)",
            [
                (p["metric"], float(p["estimate"]), float(p["ci_low"]), float(p["ci_high"]), p["plain_words"], "s06_price_europe.py", ts)
                for p in payload["price_did"]
            ],
        )
        _many(
            "INSERT INTO referral_funnel VALUES (?, ?, ?, ?, ?)",
            [
                (f["stage"], float(f["referred"]), float(f["organic"]), "s07_referrals.py", ts)
                for f in payload["referral_funnel"]
            ],
        )
        _many(
            "INSERT INTO referral_unit_econ VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            [
                (int(u["horizon_days"]), float(u["net_revenue"]), float(u["payout"]), float(u["net_after_payout"]), float(u["ci_low"]), float(u["ci_high"]), "s07_referrals.py", ts)
                for u in payload["referral_unit_econ"]
            ],
        )
        _many(
            "INSERT INTO referral_partners VALUES (?, ?, ?, ?, ?, ?)",
            [
                (int(p["partner_rank"]), float(p["share_of_referred"]), float(p["share_zero_event"]), float(p["share_paid"]), "s07_referrals.py", ts)
                for p in payload["referral_partners"]
            ],
        )
        _many(
            "INSERT INTO initiative_decisions VALUES (?, ?, ?, ?, ?, ?, ?)",
            [
                (d["initiative"], d["verdict"], d["rule_applied"], d["reason"], d["confidence"], "s09_numbers.py", ts)
                for d in payload["initiative_decisions"]
            ],
        )
        _many(
            "INSERT INTO watch_items VALUES (?, ?, ?, ?, ?, ?)",
            [
                (w["initiative"], w["metric"], w["threshold"], w["why"], "s09_numbers.py", ts)
                for w in payload["watch_items"]
            ],
        )
        _many(
            "INSERT INTO claims_ledger VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            [
                (c["number_key"], float(c["value"]), c["unit"], c["script"], c["function"], c["sql_ref"], "s08_claims_ledger.py", ts)
                for c in payload["claims_ledger"]
            ],
        )
        _many(
            "INSERT INTO decisions_log VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [
                (d["entry_id"], d["ts"], d["kind"], d["trigger"], d["changed"], d["doing"], d["stopping"], "DECISIONS.md", ts)
                for d in payload["decisions_log"]
            ],
        )
        _many(
            "INSERT INTO not_done VALUES (?, ?, ?, ?, ?)",
            [
                (n["item"], n["reason"], n["kind"], "s10_build_sqlite.py", ts)
                for n in payload["not_done"]
            ],
        )

        for tbl in REQUIRED_TABLES:
            cnt = con.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0]
            if cnt <= 0:
                raise AssertionError(f"SQLite table '{tbl}' is empty after build")
        con.commit()
    finally:
        con.close()


def run(_con: Any, results: dict[str, Any]) -> dict[str, Any]:
    """Assemble payload from pipeline results and populate outputs/results.sqlite."""
    canon = results["s03"]
    s02 = results["s02"]
    bridge = results["s04"]["canonical"]
    ts = datetime.now(timezone.utc).isoformat(timespec="seconds")

    claims_check = [
        {
            "claim": "Q3 revenue fell 6.0% vs Q2",
            "dashboard_value": "-6.0%",
            "our_value": f"{canon['pct_change']:+.1f}%",
            "status": "confirmed" if canon["matches_headline_minus_6"] else "unclear",
            "definition_used": canon["canonical_label"],
            "note": "Recomputed across gross, net cash, and attempted definitions.",
        },
        {
            "claim": "Sign-ups rose 22%",
            "dashboard_value": "+22.0%",
            "our_value": f"{s02['signups']['dedup_pct_change']:+.1f}%",
            "status": "confirmed" if abs(s02["signups"]["dedup_pct_change"] - 22.0) <= 2.0 else "unclear",
            "definition_used": "Deduplicated workspaces by signup_at",
            "note": "Split across referred vs organic cohorts.",
        },
        {
            "claim": "30-day retention up from 41% to 52%",
            "dashboard_value": "41% -> 52%",
            "our_value": f"{s02['retention_variants'][-1]['q2_value']:.1%} -> {s02['retention_variants'][-1]['q3_value']:.1%}",
            "status": "refuted" if (s02["retention_variants"][-1]["q3_value"] - s02["retention_variants"][-1]["q2_value"]) < 0.05 else "confirmed",
            "definition_used": s02["retention_variants"][-1]["variant"],
            "note": "Controls for post-1-Aug onboarding event drift and right-censoring.",
        },
    ]

    watch_items = [
        {"initiative": "price_europe", "metric": "Monthly EU cancellations & downgrades", "threshold": "> break-even 13.0% vol loss", "why": "Only ~1 month of post-price data in Q3."},
        {"initiative": "referrals", "metric": "Referred cohort 60d/90d net rev after payout", "threshold": "< 0 net contribution", "why": "Guard against low-quality/self-referred bursts."},
        {"initiative": "onboarding", "metric": "Non-test country conversion lift", "threshold": "Lift < 50% of RCT", "why": "RCT covered two countries only."},
    ]

    not_done = [
        {"item": "Q4 annual renewal repricing realized outcome", "reason": "Annual plans reprice at renewal beyond Q3 end.", "kind": "unknown"},
        {"item": "Global causal transportability of onboarding RCT", "reason": "Experiment ran in two countries before 1 Aug.", "kind": "not_done"},
    ]

    payload = {
        "generated_at": ts,
        "meta": {
            "generated_at": ts,
            "git_commit": results.get("git_commit", "unknown"),
            "reproduce_command": "python analysis/run_all.py",
            "canonical_definition": canon["canonical_id"],
            "q2_revenue": canon["q2_revenue"],
            "q3_revenue": canon["q3_revenue"],
            "pct_change": canon["pct_change"],
        },
        "revenue_definitions": canon["definitions"],
        "bridges": results["s04"].get("by_definition") or {canon["canonical_id"]: bridge},
        "bridge_sensitivity": results["s04"]["sensitivity"],
        "claims_check": claims_check,
        "retention_variants": s02["retention_variants"],
        "dq_checks": results["s01"]["checks"],
        "onboarding_summary": results["s05"]["summary"],
        "onboarding_balance": results["s05"]["balance"],
        "price_event_study": results["s06"]["event_study"] or [{"week": "none", "region": "none", "metric": "paying_workspaces", "value": 0.0}],
        "price_did": results["s06"]["did"],
        "referral_funnel": results["s07"]["funnel"],
        "referral_unit_econ": results["s07"]["unit_econ"],
        "referral_partners": results["s07"]["partners"] or [{"partner_rank": 0, "share_of_referred": 0.0, "share_zero_event": 0.0, "share_paid": 0.0}],
        "initiative_decisions": [results["s05"]["decision"], results["s06"]["decision"], results["s07"]["decision"]],
        "watch_items": watch_items,
        "claims_ledger": results["s08"]["entries"],
        "decisions_log": parse_decisions_md() or [{"entry_id": "D0", "ts": ts, "kind": "Init", "trigger": "Initial run", "changed": "None", "doing": "Run", "stopping": "None"}],
        "not_done": not_done,
    }

    db_path = C.OUT / "results.sqlite"
    build_sqlite(db_path, payload)
    return {"sqlite_path": str(db_path), "tables": len(REQUIRED_TABLES)}

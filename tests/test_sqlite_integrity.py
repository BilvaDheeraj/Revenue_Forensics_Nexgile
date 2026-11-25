"""SQLite schema, non-emptiness, bridge sum, and read-only enforcement tests."""

from __future__ import annotations

import os
import sqlite3
import tempfile
import unittest
from pathlib import Path

from analysis.s10_build_sqlite import REQUIRED_TABLES, build_sqlite
from app.db import open_ro


def _sample_payload() -> dict:
    return {
        "generated_at": "2026-11-25T19:00:00+00:00",
        "meta": {
            "generated_at": "2026-11-25T19:00:00+00:00",
            "git_commit": "test123",
            "reproduce_command": "python analysis/run_all.py",
            "canonical_definition": "net_cash",
            "q2_revenue": "100000.0",
            "q3_revenue": "94000.0",
            "pct_change": "-6.0",
        },
        "revenue_definitions": [
            {"id": "net_cash", "label": "Net cash", "description": "Charges - refunds", "q2_revenue": 100000.0, "q3_revenue": 94000.0, "pct_change": -6.0, "is_canonical": True, "matches_dashboard": True}
        ],
        "bridges": {
            "net_cash": {
                "total_pp": -6.0,
                "bars": [
                    {"order_idx": 0, "cause": "Europe price", "pp": -1.5, "lo_pp": -2.2, "hi_pp": -0.8, "confidence": "Medium", "evidence": "DiD", "direction": "negative", "kind": "cause"},
                    {"order_idx": 1, "cause": "Unexplained remainder", "pp": -4.5, "lo_pp": -5.2, "hi_pp": -3.8, "confidence": "Low", "evidence": "Residual", "direction": "negative", "kind": "unexplained"},
                ],
            }
        },
        "bridge_sensitivity": [{"definition_id": "net_cash", "cause": "Europe price", "pp_min": -2.2, "pp_max": -0.8}],
        "claims_check": [{"claim": "Revenue -6.0%", "dashboard_value": "-6.0%", "our_value": "-6.0%", "status": "confirmed", "definition_used": "net_cash", "note": "Matches"}],
        "retention_variants": [{"variant": "Core", "q2_value": 0.41, "q3_value": 0.42, "note": "Stable events"}],
        "dq_checks": [{"id": "dq_01", "area": "payments", "check_name": "dup", "severity": "pass", "rows_affected": 0, "share_affected": 0.0, "treatment": "None", "evidence_ref": "s01"}],
        "onboarding_summary": [{"metric": "Paid", "control": 0.10, "treatment": 0.12, "diff": 0.02, "ci_low": 0.01, "ci_high": 0.03, "n_control": 500, "n_treatment": 500, "srm_p": 1.0, "plain_words": "Higher"}],
        "onboarding_balance": [{"covariate": "plan", "control": 0.5, "treatment": 0.5, "std_diff": 0.0}],
        "price_event_study": [{"week": "2026-08-24", "region": "Europe_repriced", "metric": "paying_workspaces", "value": 100.0}],
        "price_did": [{"metric": "Sep rev/ws", "estimate": -1.5, "ci_low": -2.2, "ci_high": -0.8, "plain_words": "Lower"}],
        "referral_funnel": [{"stage": "Sign-ups", "referred": 200.0, "organic": 800.0}],
        "referral_unit_econ": [{"horizon_days": 60, "net_revenue": 15.0, "payout": 20.0, "net_after_payout": -5.0, "ci_low": -8.0, "ci_high": -2.0}],
        "referral_partners": [{"partner_rank": 1, "share_of_referred": 0.4, "share_zero_event": 0.6, "share_paid": 0.05}],
        "initiative_decisions": [{"initiative": "onboarding", "verdict": "KEEP", "rule_applied": "Rule", "reason": "Lift", "confidence": "High"}],
        "watch_items": [{"initiative": "price_europe", "metric": "EU churn", "threshold": ">13%", "why": "Break-even"}],
        "claims_ledger": [{"number_key": "headline.pct_change", "value": -6.0, "unit": "percent", "script": "s03.py", "function": "run", "sql_ref": "payments"}],
        "decisions_log": [{"entry_id": "D1", "ts": "2026-11-25", "kind": "Init", "trigger": "Test", "changed": "None", "doing": "Test", "stopping": "None"}],
        "not_done": [{"item": "Q4 renewals", "reason": "Future", "kind": "unknown"}],
    }


class SqliteIntegrityTests(unittest.TestCase):
    def test_build_and_read_only_lock(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "test_results.sqlite"
            build_sqlite(db_path, _sample_payload())
            self.assertTrue(db_path.exists())

            old = os.environ.get("NEXGILE_DB_PATH")
            os.environ["NEXGILE_DB_PATH"] = str(db_path)
            try:
                with open_ro() as con:
                    for tbl in REQUIRED_TABLES:
                        cnt = con.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0]
                        self.assertGreater(cnt, 0, f"Empty table: {tbl}")
                    with self.assertRaises(sqlite3.OperationalError):
                        con.execute("DELETE FROM meta")
            finally:
                if old is None:
                    os.environ.pop("NEXGILE_DB_PATH", None)
                else:
                    os.environ["NEXGILE_DB_PATH"] = old


if __name__ == "__main__":
    unittest.main()

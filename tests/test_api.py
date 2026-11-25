"""FastAPI endpoint tests covering missing-DB 503 contract and populated DB queries."""

from __future__ import annotations

import importlib.util
import os
import tempfile
import unittest
from pathlib import Path

from analysis.s10_build_sqlite import build_sqlite

HAS_FASTAPI = importlib.util.find_spec("fastapi") is not None


@unittest.skipUnless(HAS_FASTAPI, "FastAPI not installed")
class ApiTests(unittest.TestCase):
    def test_missing_db_returns_503_and_health_awaiting(self) -> None:
        from fastapi.testclient import TestClient
        from app.main import create_app

        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "does_not_exist.sqlite"
            old = os.environ.get("NEXGILE_DB_PATH")
            os.environ["NEXGILE_DB_PATH"] = str(missing)
            try:
                client = TestClient(create_app())
                h = client.get("/api/health")
                self.assertEqual(h.status_code, 200)
                self.assertFalse(h.json()["db_exists"])
                self.assertEqual(h.json()["status"], "awaiting_data")

                b = client.get("/api/bridge")
                self.assertEqual(b.status_code, 503)
                self.assertEqual(b.json()["error"], "database_not_ready")
                self.assertIn("Content-Security-Policy", b.headers)
            finally:
                if old is None:
                    os.environ.pop("NEXGILE_DB_PATH", None)
                else:
                    os.environ["NEXGILE_DB_PATH"] = old

    def test_all_endpoints_200_with_valid_sqlite(self) -> None:
        from fastapi.testclient import TestClient
        from app.main import create_app

        payload = {
            "generated_at": "2026-11-25T19:00:00+00:00",
            "meta": {"generated_at": "2026-11-25T19:00:00+00:00", "git_commit": "abc1234", "reproduce_command": "python analysis/run_all.py", "canonical_definition": "net_cash", "q2_revenue": "100000", "q3_revenue": "94000", "pct_change": "-6.0%"},
            "revenue_definitions": [{"id": "net_cash", "label": "Net cash", "description": "Net", "q2_revenue": 100000.0, "q3_revenue": 94000.0, "pct_change": -6.0, "is_canonical": True, "matches_dashboard": True}],
            "bridges": {"net_cash": {"total_pp": -6.0, "bars": [{"order_idx": 0, "cause": "Europe price", "pp": -2.0, "lo_pp": -2.5, "hi_pp": -1.5, "confidence": "Medium", "evidence": "DiD", "direction": "negative", "kind": "cause"}, {"order_idx": 1, "cause": "Unexplained remainder", "pp": -4.0, "lo_pp": -4.5, "hi_pp": -3.5, "confidence": "Low", "evidence": "Residual", "direction": "negative", "kind": "unexplained"}]}},
            "bridge_sensitivity": [{"definition_id": "net_cash", "cause": "Europe price", "pp_min": -2.5, "pp_max": -1.5}],
            "claims_check": [{"claim": "Revenue", "dashboard_value": "-6.0%", "our_value": "-6.0%", "status": "confirmed", "definition_used": "net_cash", "note": "OK"}],
            "retention_variants": [{"variant": "Core", "q2_value": 0.41, "q3_value": 0.42, "note": "Stable"}],
            "dq_checks": [{"id": "dq_01", "area": "payments", "check_name": "dup", "severity": "pass", "rows_affected": 0, "share_affected": 0.0, "treatment": "None", "evidence_ref": "s01"}],
            "onboarding_summary": [{"metric": "Paid", "control": 0.1, "treatment": 0.12, "diff": 0.02, "ci_low": 0.01, "ci_high": 0.03, "n_control": 100, "n_treatment": 100, "srm_p": 1.0, "plain_words": "Higher"}],
            "onboarding_balance": [{"covariate": "plan", "control": 0.5, "treatment": 0.5, "std_diff": 0.0}],
            "price_event_study": [{"week": "2026-08-24", "region": "Europe_repriced", "metric": "paying_workspaces", "value": 100.0}],
            "price_did": [{"metric": "Sep rev", "estimate": -2.0, "ci_low": -2.5, "ci_high": -1.5, "plain_words": "Lower"}],
            "referral_funnel": [{"stage": "Sign-ups", "referred": 200.0, "organic": 800.0}],
            "referral_unit_econ": [{"horizon_days": 60, "net_revenue": 15.0, "payout": 20.0, "net_after_payout": -5.0, "ci_low": -8.0, "ci_high": -2.0}],
            "referral_partners": [{"partner_rank": 1, "share_of_referred": 0.4, "share_zero_event": 0.6, "share_paid": 0.05}],
            "initiative_decisions": [{"initiative": "onboarding", "verdict": "KEEP", "rule_applied": "Rule", "reason": "Lift", "confidence": "High"}],
            "watch_items": [{"initiative": "price_europe", "metric": "EU churn", "threshold": ">13%", "why": "Break-even"}],
            "claims_ledger": [{"number_key": "headline.pct_change", "value": -6.0, "unit": "percent", "script": "s03.py", "function": "run", "sql_ref": "payments"}],
            "decisions_log": [{"entry_id": "D1", "ts": "2026-11-25", "kind": "Init", "trigger": "Test", "changed": "None", "doing": "Test", "stopping": "None"}],
            "not_done": [{"item": "Q4 renewals", "reason": "Future", "kind": "unknown"}],
        }

        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "test_api.sqlite"
            build_sqlite(db_path, payload)
            old = os.environ.get("NEXGILE_DB_PATH")
            os.environ["NEXGILE_DB_PATH"] = str(db_path)
            try:
                client = TestClient(create_app())
                endpoints = (
                    "/api/health",
                    "/api/meta",
                    "/api/memo",
                    "/api/claims-check",
                    "/api/retention-variants",
                    "/api/revenue-definitions",
                    "/api/bridge",
                    "/api/bridge/sensitivity",
                    "/api/onboarding",
                    "/api/price-europe",
                    "/api/referrals",
                    "/api/initiatives",
                    "/api/watch",
                    "/api/data-quality",
                    "/api/ledger?q=headline",
                    "/api/decisions-log",
                    "/api/not-done",
                )
                for url in endpoints:
                    resp = client.get(url)
                    self.assertEqual(resp.status_code, 200, f"{url} returned {resp.status_code}: {resp.text}")
                self.assertTrue(client.get("/api/bridge").json()["sums_to_total"])
                for page in ("/", "/auth", "/login", "/signup", "/workbench"):
                    self.assertEqual(client.get(page).status_code, 200, f"Page {page} failed")
            finally:
                if old is None:
                    os.environ.pop("NEXGILE_DB_PATH", None)
                else:
                    os.environ["NEXGILE_DB_PATH"] = old

    def test_auth_signup_login_logout_roundtrip(self) -> None:
        from fastapi.testclient import TestClient
        from app.main import create_app

        with tempfile.TemporaryDirectory() as tmp:
            auth_db = Path(tmp) / "auth.sqlite"
            old = os.environ.get("NEXGILE_AUTH_DB_PATH")
            os.environ["NEXGILE_AUTH_DB_PATH"] = str(auth_db)
            try:
                client = TestClient(create_app())
                self.assertFalse(client.get("/api/auth/me").json()["authenticated"])

                bad_pw = client.post(
                    "/api/auth/signup",
                    json={"full_name": "Ada", "email": "ada@nexgile.local", "role": "Analyst", "password": "short"},
                )
                self.assertEqual(bad_pw.status_code, 400)

                created = client.post(
                    "/api/auth/signup",
                    json={"full_name": "Ada Lovelace", "email": "ada@nexgile.local", "role": "Analyst", "password": "StrongPassword123"},
                )
                self.assertEqual(created.status_code, 201)
                self.assertTrue(created.json()["authenticated"])

                dup = client.post(
                    "/api/auth/signup",
                    json={"full_name": "Ada Lovelace", "email": "ada@nexgile.local", "role": "Analyst", "password": "StrongPassword123"},
                )
                self.assertEqual(dup.status_code, 409)

                me = client.get("/api/auth/me")
                self.assertTrue(me.json()["authenticated"])
                self.assertEqual(me.json()["user"]["email"], "ada@nexgile.local")

                self.assertEqual(client.post("/api/auth/logout").status_code, 200)
                self.assertFalse(client.get("/api/auth/me").json()["authenticated"])

                wrong = client.post(
                    "/api/auth/login",
                    json={"email": "ada@nexgile.local", "password": "WrongPassword123"},
                )
                self.assertEqual(wrong.status_code, 401)

                ok_login = client.post(
                    "/api/auth/login",
                    json={"email": "ada@nexgile.local", "password": "StrongPassword123"},
                )
                self.assertEqual(ok_login.status_code, 200)
                self.assertTrue(ok_login.json()["authenticated"])
            finally:
                if old is None:
                    os.environ.pop("NEXGILE_AUTH_DB_PATH", None)
                else:
                    os.environ["NEXGILE_AUTH_DB_PATH"] = old


if __name__ == "__main__":
    unittest.main()

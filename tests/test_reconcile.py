"""Statistical and template reconciliation invariant tests."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from analysis.s09_numbers import render_report
from analysis.stats_utils import kitagawa, smd, srm_check, two_prop_z


class ReconcileTests(unittest.TestCase):
    def test_srm_equal_arms(self) -> None:
        chi2, p, plain = srm_check(5000, 5000, 0.5)
        self.assertAlmostEqual(chi2, 0.0)
        self.assertAlmostEqual(p, 1.0)
        self.assertIn("50.00%", plain)

    def test_two_prop_z_equal(self) -> None:
        diff, z, p, plain = two_prop_z(50, 100, 50, 100)
        self.assertAlmostEqual(diff, 0.0)
        self.assertAlmostEqual(z, 0.0)
        self.assertAlmostEqual(p, 1.0)
        self.assertIn("chance", plain)

    def test_kitagawa_identity(self) -> None:
        r0, s0 = {"monthly": 0.4, "annual": 0.7}, {"monthly": 0.7, "annual": 0.3}
        r1, s1 = {"monthly": 0.5, "annual": 0.65}, {"monthly": 0.35, "annual": 0.65}
        mix, within = kitagawa(r0, s0, r1, s1)
        overall0 = sum(s0[k] * r0[k] for k in r0)
        overall1 = sum(s1[k] * r1[k] for k in r1)
        self.assertAlmostEqual(mix + within, overall1 - overall0, places=9)

    def test_smd_identical_zero(self) -> None:
        self.assertAlmostEqual(smd([1.0, 2.0, 3.0], [1.0, 2.0, 3.0]), 0.0)

    def test_report_template_has_no_hand_typed_digits(self) -> None:
        sample_numbers = {
            "run": {"command": "python analysis/run_all.py", "minutes": 0.1, "peak_mb": 42},
            "headline": {
                "q2_fmt": "100.00",
                "q3_fmt": "94.00",
                "pct_fmt": "-6.0%",
                "signups_pct_fmt": "+22.0%",
                "ret_raw_fmt": "41.0% -> 52.0%",
                "ret_core_fmt": "41.0% -> 42.0%",
                "canonical_def": "net_cash",
            },
            "bridge": {"total_fmt": "-6.0%", "table_md": "| Cause | Size |\n|---|---|\n| Total | -6.0 |"},
            "decision": {
                "onboarding": {"verdict": "KEEP", "reason": "Positive", "rule_applied": "Rule", "confidence": "High"},
                "price": {"verdict": "CHANGE", "reason": "Mixed", "rule_applied": "Rule", "confidence": "Medium"},
                "referral": {"verdict": "STOP", "reason": "Negative", "rule_applied": "Rule", "confidence": "Medium"},
            },
            "sections": {
                "confidence_summary": "Onboarding: High; Price: Medium; Referrals: Medium.",
                "watch_summary": "Watch EU monthly churn and Q4 renewals.",
                "onboarding_summary": "Summary",
                "price_summary": "Summary",
                "referral_summary": "Summary",
                "dq_table_md": "| Area | Check | Status |\n|---|---|---|\n| payments | dup | pass |",
                "agent_errors": "None",
                "not_done": "Pending",
            },
        }
        with tempfile.TemporaryDirectory() as tmp:
            out_md = Path(tmp) / "REPORT.md"
            rendered = render_report(sample_numbers, out_path=out_md)
            self.assertTrue(out_md.exists())
            self.assertIn("-6.0%", rendered)
            self.assertIn("How sure we are.", rendered)
            self.assertIn("What we will watch next.", rendered)

            bad_tpl = Path(tmp) / "bad.tmpl"
            bad_tpl.write_text("# 1. Memo\nRevenue dropped 42 percent.\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                render_report(sample_numbers, template_path=bad_tpl, out_path=out_md)

            long_numbers = dict(sample_numbers)
            long_numbers["sections"] = dict(sample_numbers["sections"], watch_summary=" ".join(["word"] * 460))
            with self.assertRaises(ValueError):
                render_report(long_numbers, out_path=out_md)


if __name__ == "__main__":
    unittest.main()

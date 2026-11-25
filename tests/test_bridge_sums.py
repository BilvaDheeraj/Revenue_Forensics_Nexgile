"""Revenue bridge sum and largest-remainder rounding tests."""

from __future__ import annotations

import unittest

from analysis.s04_bridge import assemble_bridge
from analysis.stats_utils import largest_remainder


class BridgeSumTests(unittest.TestCase):
    def test_largest_remainder_exact_sum(self) -> None:
        vals = [-1.04, 0.52, -2.31, -3.17]
        rounded = largest_remainder(vals, sum(vals), decimals=1)
        self.assertAlmostEqual(sum(rounded), -6.0, places=9)

    def test_assemble_bridge_never_rescales_causes(self) -> None:
        causes = [
            {"name": "Europe price", "delta": -1500.0, "lo": -2200.0, "hi": -800.0, "design": "did", "evidence": "DiD"},
            {"name": "Referral programme", "delta": 900.0, "lo": 0.0, "hi": 1800.0, "design": "accounting", "evidence": "Bounds"},
            {"name": "Onboarding flow", "delta": 400.0, "lo": -100.0, "hi": 900.0, "design": "rct", "evidence": "RCT"},
        ]
        res = assemble_bridge(100000.0, 94000.0, causes)
        self.assertTrue(res["sums_to_total"])
        self.assertAlmostEqual(res["total_pp"], -6.0, places=9)
        self.assertAlmostEqual(sum(b["pp"] for b in res["bars"]), -6.0, places=9)
        self.assertAlmostEqual(sum(b["pp_shown"] for b in res["bars"]), -6.0, places=9)
        self.assertEqual(res["bars"][-1]["kind"], "unexplained")
        self.assertAlmostEqual(res["bars"][-1]["pp"], -5.8, places=9)


if __name__ == "__main__":
    unittest.main()

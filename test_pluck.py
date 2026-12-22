from copy import deepcopy
from decimal import Decimal
import json
from pathlib import Path
import unittest

from pluck import evaluate


class MarketTests(unittest.TestCase):
    def setUp(self):
        self.snapshot = json.loads(Path(__file__).with_name("mock_market.json").read_text())

    def run_market(self, budget=5_000_000, fee=Decimal(3)):
        return {row["id"]: row for row in evaluate(self.snapshot, budget, fee)}

    def test_alert_uses_conservative_sale_price_after_fees(self):
        row = self.run_market()["fresh"]
        self.assertEqual((row["status"], row["resale"], row["net_profit"]),
                         ("DEMO ALERT", 455000, 282700))

    def test_stale_inferred_supply_low_margin_and_exposure(self):
        rows = self.run_market()
        for key, reason in {"stale": "stale", "thin": "verified", "supply": "supply",
                            "expensive": "margin", "oversized": "exposure",
                            "duplicate exposure": "shortlist"}.items():
            self.assertIn(reason, rows[key]["status"])
        self.assertEqual(rows["thin"]["verified_sales"], 0)

    def test_other_world_or_duplicate_sales_do_not_inflate_volume(self):
        self.snapshot["sales"] = self.snapshot["sales"][:2]
        same_sale = self.snapshot["sales"][0]
        self.snapshot["sales"].extend(deepcopy(same_sale) for _ in range(5))
        self.snapshot["sales"].extend({**same_sale, "id": f"foreign{i}", "server": "Zenith"} for i in range(5))
        self.assertEqual(self.run_market()["fresh"]["verified_sales"], 2)
        self.assertIn("Not enough", self.run_market()["fresh"]["status"])

    def test_tighter_budget_and_higher_fees(self):
        self.assertIn("exposure", self.run_market(2_000_000)["fresh"]["status"])
        self.assertIn("margin", self.run_market(fee=Decimal(30))["fresh"]["status"])


if __name__ == "__main__":
    unittest.main()

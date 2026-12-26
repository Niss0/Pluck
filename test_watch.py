from datetime import datetime, timedelta, timezone
from decimal import Decimal
import json
from pathlib import Path
import tempfile
import unittest

from watch import demo_market, load_market, profit_floor, scan


class WatchTests(unittest.TestCase):
    def setUp(self):
        self.market = demo_market()
        self.offer = self.market["listings"][0]
        self.budget = 5_000_000

    def test_percentage_scales_and_rounds_up(self):
        self.assertEqual(profit_floor(1_000_000), 50_000)
        self.assertEqual(profit_floor(5_000_001), 250_001)
        self.assertEqual(profit_floor(2_000_000, Decimal("7.5")), 150_000)
        self.assertTrue(scan(self.market, {}, self.budget))
        self.assertFalse(scan(self.market, {}, 8_000_000))

    def test_exact_threshold_and_one_meso_short(self):
        self.offer.update(qty=1, unit_price=147_215)
        self.assertEqual(scan(self.market, {}, self.budget)[0]["net_profit"], 250_000)
        self.offer["unit_price"] += 1
        self.assertFalse(scan(self.market, {}, self.budget))

    def test_small_deal_even_with_high_roi(self):
        self.offer.update(qty=1, unit_price=10_000)
        for sale in self.market["sales"]:
            sale["unit_price"] = 23_000
        self.assertFalse(scan(self.market, {}, self.budget))

    def test_stress_fee_and_roi(self):
        row = scan(self.market, {}, self.budget)[0]
        self.assertEqual((row["resale"], row["net_profit"]), (409_500, 354_430))
        self.assertFalse(scan(self.market, {}, self.budget, roi=Decimal(81)))
        self.assertFalse(scan(self.market, {}, self.budget, fee=Decimal(20)))

    def test_notify_once_until_cheaper(self):
        seen = {}
        self.assertTrue(scan(self.market, seen, self.budget))
        self.assertFalse(scan(self.market, seen, self.budget))
        self.offer["unit_price"] -= 1
        self.assertTrue(scan(self.market, seen, self.budget))

    def test_reject_thin_or_inferred(self):
        self.market["sales"][0]["status"] = "inferred"
        self.assertFalse(scan(self.market, {}, self.budget))
        for sale in self.market["sales"]:
            sale.update(status="verified", age_hours=18)
        self.assertFalse(scan(self.market, {}, self.budget))

    def test_competition_limits_exit(self):
        self.market["listings"].append(dict(self.offer, id="rival", unit_price=270_000))
        self.assertFalse(scan(self.market, {}, self.budget))

    def test_snapshot_aging_and_clock_skew(self):
        now = datetime.now(timezone.utc)
        self.market["captured_at"] = now.isoformat()
        self.offer["age_minutes"] = 4.5
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "input.json"
            path.write_text(json.dumps(self.market), encoding="utf-8")
            self.assertTrue(scan(load_market(path, now), {}, self.budget))
            aged = load_market(path, now + timedelta(seconds=31))
            self.assertFalse(scan(aged, {}, self.budget))
            for seconds in (-1, 121):
                with self.assertRaises(ValueError):
                    load_market(path, now + timedelta(seconds=seconds))

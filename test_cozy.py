import json
import sqlite3
import unittest
from unittest.mock import Mock

from cozy import history, refresh, setup


class HistoryTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        setup(self.db)
        self.data = dict(world="Windia", updated_at="2026-01-01T00:00:00Z",
                         items=[dict(item_id=1, name="Sample", usual=123, basis="listed",
                                     listings=15, sales=0)])
        self.now = 1767225600

    def test_history_cache_and_basis(self):
        fetch = Mock(return_value=(200, "tag", json.dumps(self.data)))
        refresh(self.db, "test", self.now, fetch)
        refresh(self.db, "test", self.now+60, fetch)
        self.assertEqual(fetch.call_count, 1)
        self.assertEqual(list(history(self.db, "sample"))[0][3:], (123, "listed", "", 15))
        fetch.return_value = (304, None, b"")
        refresh(self.db, "test", self.now+21600, fetch)
        fetch.assert_called_with("test", "tag")
        self.assertEqual(len(list(history(self.db, "sample"))), 1)

    def test_world_and_key(self):
        self.data["world"] = "Zenith"
        fetch = Mock(return_value=(200, None, json.dumps(self.data)))
        with self.assertRaises(ValueError):
            refresh(self.db, "", self.now, fetch)
        fetch.assert_not_called()
        with self.assertRaises(ValueError):
            refresh(self.db, "test", self.now, fetch)
        self.assertEqual(list(history(self.db, "sample")), [])

    def test_rate_limit(self):
        fetch = Mock(return_value=(429, None, b""))
        with self.assertRaises(ValueError):
            refresh(self.db, "test", self.now, fetch)
        refresh(self.db, "test", self.now+1, fetch)
        self.assertEqual(fetch.call_count, 1)

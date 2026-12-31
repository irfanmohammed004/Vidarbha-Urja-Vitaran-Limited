import sys
import unittest
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import measures


class TestMeasures(unittest.TestCase):
    def test_known_rows(self):
        df = pd.DataFrame({
            "hours_to_close": [2.0, 4.0, 6.0, 10.0, None],
            "allowed_hours": [5.0, 5.0, 5.0, 8.0, 5.0],
            "status": ["CLOSED", "CLOSED", "CLOSED", "CLOSED", "OPEN"],
        })
        self.assertEqual(measures.volume(df), 5)
        self.assertEqual(measures.open_backlog(df), 1)
        self.assertEqual(measures.median_time_to_close_hours(df), 5.0)
        self.assertAlmostEqual(measures.p90_time_to_close_hours(df), 8.8)
        self.assertAlmostEqual(measures.share_closed_within_sla(df), 0.5)

    def test_empty_and_all_null(self):
        empty = pd.DataFrame({
            "hours_to_close": pd.Series([], dtype="float64"),
            "allowed_hours": pd.Series([], dtype="float64"),
            "status": pd.Series([], dtype="str"),
        })
        self.assertEqual(measures.volume(empty), 0)
        self.assertEqual(measures.open_backlog(empty), 0)
        self.assertIsNone(measures.median_time_to_close_hours(empty))
        self.assertIsNone(measures.p90_time_to_close_hours(empty))
        self.assertIsNone(measures.share_closed_within_sla(empty))


if __name__ == "__main__":
    unittest.main()


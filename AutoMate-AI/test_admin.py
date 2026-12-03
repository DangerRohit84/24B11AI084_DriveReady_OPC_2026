"""Owner decisions and Sheets recovery against a disposable rental calendar."""
from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from admin import dispatch
from rentals import IST, connect, request
from sheet_sync import HEADERS


class AdminTests(unittest.TestCase):
    def test_decision_retry_and_calendar_conflict(self):
        with TemporaryDirectory() as tmp, closing(connect(":memory:")) as db:
            start = datetime.now(IST) + timedelta(days=2)
            dates = [day.strftime("%Y-%m-%d %H:%M") for day in (start, start + timedelta(days=1))]
            one = request(db, "First", "VIZ-01", *dates)
            with self.assertRaisesRegex(ValueError, "unavailable"):
                request(db, "Second", "VIZ-01", *dates)
            # Simulate legacy conflicting records created before the hold rule.
            with db:
                two = db.execute("INSERT INTO requests(alias,vehicle,pickup,dropoff,total) VALUES (?,?,?,?,?)", ("Second","VIZ-01",*dates,2100)).lastrowid
            tab = Mock()
            with patch("sheet_sync.ROOT", Path(tmp)), patch("sheet_sync.settings", return_value=("book","key")), patch("admin.settings", return_value=("book","key")), patch("sheet_sync.worksheet", return_value=tab):
                tab.col_values.side_effect = TimeoutError()
                self.assertIn("retry", dispatch(db, "approve", {"id":one})["message"])
                self.assertEqual(db.execute("SELECT status FROM requests WHERE id=?", (one,)).fetchone()[0], "approved")
                with self.assertRaisesRegex(ValueError, "conflict"):
                    dispatch(db, "approve", {"id":two})
                dispatch(db, "decline", {"id":two})
                tab.col_values.side_effect = [[], [HEADERS[0], f"RENT-{one}"]]
                for _ in range(2):
                    dispatch(db, "sync", {"id":one})
                self.assertEqual(tab.append_rows.call_count, 1)
                self.assertTrue(next(r for r in dispatch(db,"list",{})["rows"] if r["id"]==one)["synced"])
                with self.assertRaises(ValueError):
                    dispatch(db, "sync", {"id":two})

import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path
from threading import Barrier

from rentals import IST, connect, decide, quotes, request, return_car


class RentalTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "test.db"
        self.db = connect(self.path)
        self.addCleanup(self.db.close)
        start = (datetime.now(IST) + timedelta(days=7)).replace(hour=18, minute=0)
        self.times = [(start + timedelta(hours=h)).strftime("%Y-%m-%d %H:%M") for h in (0, 48, 72)]

    def test_price_budget_and_adjacent_bookings(self):
        start, end, after = self.times
        matches = quotes(self.db, "vizag", start, end, "hatchback", "automatic", 5000)
        self.assertEqual([r["total"] for r in matches], [4200, 4700])
        one = request(self.db, "One", "VIZ-01", start, end)
        decide(self.db, one, True)
        self.assertFalse(quotes(self.db, "Vizag", start, end, budget=4200))
        self.assertTrue(quotes(self.db, "Vizag", end, after, budget=2100))
        with self.assertRaises(ValueError):
            request(self.db, "Late", "VIZ-01", start, end)

    def test_one_open_booking_across_channels_and_return(self):
        start, end, after = self.times
        phone = "+12025550188"
        args = ("Renter", "VIZ-01", start, end)
        booking = request(self.db, *args, web=("browser", "submit"), phone=phone)
        self.assertEqual(request(self.db, *args, web=("browser", "submit"), phone=phone), booking)
        for next_phone in (phone, "+12025550189"):
            with self.assertRaisesRegex(ValueError, "open booking"):
                request(self.db, *args, web=("browser", "again"), phone=next_phone)
        decide(self.db, booking, True)
        with self.assertRaisesRegex(ValueError, "open booking"):
            request(self.db, "Another alias", "VIZ-02", end, after, telegram=(9, 10), phone=phone)
        with self.assertRaises(ValueError):
            return_car(self.db, booking, session="another browser")
        for _ in range(2):
            self.assertEqual(return_car(self.db, booking, session="browser"), "returned")
        self.assertTrue(any(r["id"]=="VIZ-01" for r in quotes(self.db, "Vizag", start, end)))
        self.assertGreater(request(self.db, *args, telegram=(9, 10), phone=phone), booking)

    def test_simultaneous_requests(self):
        start, end, after = self.times
        gate = Barrier(2)
        def book(alias):
            db = connect(self.path)
            try:
                gate.wait(timeout=5)
                return request(db, alias, "VIZ-01", start, end)
            except ValueError:
                return "conflict"
            finally:
                db.close()
        with ThreadPoolExecutor(2) as pool:
            results=list(pool.map(book, ["One","Two"]))
        self.assertEqual(results.count("conflict"),1)
        number=next(x for x in results if isinstance(x,int))
        self.assertNotIn("VIZ-01",[r["id"] for r in quotes(self.db,"Vizag",start,end)])
        self.assertIn("VIZ-01",[r["id"] for r in quotes(self.db,"Vizag",end,after)])
        decide(self.db,number,False)
        self.assertIn("VIZ-01",[r["id"] for r in quotes(self.db,"Vizag",start,end)])
        new=request(self.db,"Three","VIZ-01",start,end)
        self.assertEqual(decide(self.db,new,True),"approved")

import unittest
from datetime import datetime,timedelta
from rentals import IST,connect,request,decide,cancel_booking

class CancellationTests(unittest.TestCase):
    def test_cancel(self):
        db=connect(":memory:")
        start=datetime.now(IST)+timedelta(days=3)
        dates=(start.strftime("%Y-%m-%d %H:%M"),(start+timedelta(days=1)).strftime("%Y-%m-%d %H:%M"))
        n=request(db,"Test","VIZ-01",*dates,web=("session-a","token-a"),phone="+12025550123")
        with self.assertRaises(ValueError): cancel_booking(db,n,session="session-b")
        self.assertEqual(cancel_booking(db,n,session="session-a"),"cancelled")
        self.assertEqual(cancel_booking(db,n,session="session-a"),"cancelled")
        self.assertEqual(db.execute("SELECT status FROM booking_history WHERE id=?",(n,)).fetchone()[0],"cancelled")
        with self.assertRaises(ValueError): decide(db,n,True)
        m=request(db,"Test","VIZ-01",*dates,web=("session-a","token-b"),phone="+12025550123")
        decide(db,m,True)
        with self.assertRaises(ValueError): cancel_booking(db,m,session="session-a")
        db.close()

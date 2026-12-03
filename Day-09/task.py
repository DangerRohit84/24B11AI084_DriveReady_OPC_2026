"""Replay the rental bot's Telegram, Sheets and Gmail routes offline."""
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "AutoMate-AI"))
from bot import choices, route, setup
from rentals import IST, connect, request


def main():
    db = connect(":memory:")
    setup(db)
    assert db.execute("SELECT count(*) FROM fleet").fetchone()[0] == 30
    messages, rows, emails = [], [], []
    def run(chat, update, message):
        reply = route(db, chat, 1, update, message,
                      lambda who, text: messages.append((who, text)),
                      lambda row: rows.append(row["id"]), emails.append)
        print(reply)
        return reply
    start = datetime.now(IST) + timedelta(days=7)
    dates = f"{start:%Y-%m-%d} 18:00 | {start + timedelta(days=2):%Y-%m-%d} 18:00"
    assert "4200" in run(2, 1, "/quote Vizag | " + dates)
    assert "2100/day" in run(2, 10, "Browse cars")
    buttons = choices(db, 2, "Browse cars")["keyboard"]
    assert "Fortuner" in buttons[0][0]
    button = next(row[0] for row in buttons if "VIZ-01" in row[0])
    assert "VIZ-30" in run(3, 40, "/rates")
    run(2, 11, button)
    pickup, dropoff = dates.split(" | ")
    for day, text in enumerate([pickup, dropoff]):
        picked, hour = text.split()
        run(2, 100 + day * 2, picked)
        assert any(hour in row for row in choices(db,2,picked)["keyboard"])
        reply = run(2, 101 + day * 2, hour)
    assert "4200" in reply
    run(2, 14, "Ravi")
    assert "mobile number" in run(2, 13, "Submit request")
    run(2, 18, "+1 202-555-0107")
    run(2, 15, "Submit request")
    assert "pending" in run(2, 16, "My bookings")
    assert "no booking" in run(3, 17, "My bookings")
    run(3, 3, "/rent Sam | VIZ-01 | " + dates)
    run(3, 19, "+1 202-555-0108")
    try:
        run(3, 20, "Submit request")
    except ValueError as error:
        assert "unavailable" in str(error)
    else:
        raise AssertionError("Overlapping request accepted")
    assert "VIZ-01" not in run(3, 21, "/quote Vizag | " + dates)
    assert "Owner access required" in run(2, 4, "/approve 1")
    run(1, 5, "/approve 1")
    run(1, 6, "/approve 1")
    assert "VIZ-01" not in run(3, 7, "/quote Vizag | " + dates)
    assert rows == [1] and len(emails) == 1
    assert [who for who, text in messages] == [1, 2]
    assert "Draft" in run(1, 9, "/promo weekend rentals")
    stamp = lambda value: value.replace("-", "").replace(" ", "").replace(":", "")
    assert "unavailable" in run(5, 30, f"/start trip_VIZ-01_{stamp(pickup)}_{stamp(dropoff)}")
    assert "4700" in run(5, 31, f"/start trip_VIZ-02_{stamp(pickup)}_{stamp(dropoff)}")
    web_id = request(db, "Web renter", "VIZ-02", pickup, dropoff, web=("demo-browser", "demo-submit"), phone="+12025550109")
    assert "+12025550109" in run(1, 32, "/pending")
    assert "Owner access required" in run(2, 33, "/pending")
    assert "approved" in run(1, 34, f"/approve {web_id}")
    assert rows == [1, web_id]
    assert "VIZ-02" not in run(3, 35, "/quote Vizag | " + dates)
    assert "Return car #1" in [r[0] for r in choices(db, 2, "My bookings")["keyboard"]]
    assert "returned" in run(2, 41, "Return car #1")
    assert "returned" in run(2, 42, "My bookings")
    def without_owner(message, update):
        return route(db, 8, 0, update, message, lambda *_: messages.append("unexpected"), rows.append, emails.append)
    assert "mobile number" in without_owner("/rent Test | VIZ-12 | " + dates, 50)
    without_owner("+12025550110", 51)
    assert "submitted" in without_owner("Submit request", 52)
    assert "pending" in without_owner("My bookings", 53)
    assert "Owner access required" in without_owner("/approve 3", 54)
    assert "unexpected" not in messages
    assert "petrol" in without_owner("/ask What fuel does VIZ-12 use?", 55)
    assert "petrol" in without_owner("What fuel does VIZ-12 use?", 56)
    assert "petrol" in without_owner("Is it petrol or diesel?", 57)
    blocked = without_owner("Book VIZ-12", 58)
    assert "#3 VIZ-12 - pending" in blocked and "Cancel car" in blocked
    assert "petrol" in without_owner("What fuel does it use?", 59)
    assert db.execute("SELECT pickup FROM rental_drafts WHERE chat=8").fetchone() is None
    assert "handed back" in without_owner("/ask Can I book a second car after approval?", 60)
    assert "Cancel car #3" in [r[0] for r in choices(db,8,"My bookings")["keyboard"]]
    assert "Confirm cancel #3" in without_owner("Cancel car #3",61)
    assert "cancelled" in without_owner("Confirm cancel #3",62)
    assert "cancelled" in without_owner("My bookings",63)
    assert "selected" in without_owner("Book VIZ-12",64)
    db.close()
    print("Verified owner approval, decline, calendar exclusion and delivery routing.")


if __name__ == "__main__":
    main()

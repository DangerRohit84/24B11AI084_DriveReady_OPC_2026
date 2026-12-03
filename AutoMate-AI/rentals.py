"""Single-operator rental quotes and atomic booking decisions."""
import json
from pathlib import Path
import re
import sqlite3
from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))
CATALOG = json.loads((Path(__file__).resolve().parent / "site/dist/fleet.json").read_text("utf8"))
FLEET = [(c["id"], c["model"], "Vizag", c["body"].lower(), c["gear"].lower(), c["rate"]) for c in CATALOG]
BRANDS = {c["id"]: c["brand"] for c in CATALOG}


def connect(path):
    db = sqlite3.connect(path, timeout=10)
    db.row_factory = sqlite3.Row
    db.executescript("""
        BEGIN IMMEDIATE;
        CREATE TABLE IF NOT EXISTS fleet (
            id TEXT PRIMARY KEY, model TEXT, city TEXT, body TEXT, gearbox TEXT, daily INTEGER);
        CREATE TABLE IF NOT EXISTS requests (
            id INTEGER PRIMARY KEY, alias TEXT, vehicle TEXT REFERENCES fleet(id),
            pickup TEXT, dropoff TEXT, total INTEGER,
            status TEXT DEFAULT 'pending' CHECK(status IN ('pending','approved','declined')));
        CREATE TABLE IF NOT EXISTS booking_contacts (
            booking INTEGER PRIMARY KEY REFERENCES requests(id), phone TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS web_requests (
            booking INTEGER PRIMARY KEY REFERENCES requests(id), session TEXT NOT NULL,
            token TEXT NOT NULL, UNIQUE(session, token));
        CREATE TABLE IF NOT EXISTS telegram_requests (
        booking INTEGER PRIMARY KEY, chat INTEGER, update_id INTEGER UNIQUE,
        sheet_done INTEGER DEFAULT 0, mail_done INTEGER DEFAULT 0, notified INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS rental_returns(
            booking INTEGER PRIMARY KEY REFERENCES requests(id), returned_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS rental_cancellations (booking INTEGER PRIMARY KEY REFERENCES requests(id), cancelled_at TEXT NOT NULL);
        CREATE VIEW IF NOT EXISTS booking_history AS
            SELECT r.id,r.alias,r.vehicle,r.pickup,r.dropoff,r.total,
                CASE WHEN z.booking IS NOT NULL THEN 'cancelled' WHEN x.booking IS NULL THEN r.status ELSE 'returned' END AS status,
                x.returned_at,c.phone,w.session,t.chat
            FROM requests r LEFT JOIN rental_returns x ON x.booking=r.id
            LEFT JOIN rental_cancellations z ON z.booking=r.id
            LEFT JOIN booking_contacts c ON c.booking=r.id
            LEFT JOIN web_requests w ON w.booking=r.id
            LEFT JOIN telegram_requests t ON t.booking=r.id;
        CREATE INDEX IF NOT EXISTS schedule ON requests(vehicle,status,pickup,dropoff);
        COMMIT;
    """)
    view = db.execute("SELECT sql FROM sqlite_master WHERE type='view' AND name='booking_history'").fetchone()[0]
    if "rental_cancellations" not in view:
        with db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("DROP VIEW booking_history")
            db.execute("""CREATE VIEW booking_history AS
                SELECT r.id,r.alias,r.vehicle,r.pickup,r.dropoff,r.total,
                CASE WHEN z.booking IS NOT NULL THEN 'cancelled' WHEN x.booking IS NULL THEN r.status ELSE 'returned' END AS status,
                x.returned_at,c.phone,w.session,t.chat
                FROM requests r LEFT JOIN rental_returns x ON x.booking=r.id
                LEFT JOIN rental_cancellations z ON z.booking=r.id
                LEFT JOIN booking_contacts c ON c.booking=r.id
                LEFT JOIN web_requests w ON w.booking=r.id
                LEFT JOIN telegram_requests t ON t.booking=r.id""")
    with db:
        db.executemany("INSERT OR IGNORE INTO fleet VALUES (?,?,?,?,?,?)", FLEET)
    return db


def local_time(value):
    result = datetime.fromisoformat(value)
    if result.tzinfo or len(value) != 16 or value[10] not in ("T", " "):
        raise ValueError("Use local pickup and return times in YYYY-MM-DD HH:MM format (IST).")
    return result.replace(tzinfo=IST)


def window(pickup, dropoff):
    start, end = local_time(pickup), local_time(dropoff)
    if start <= datetime.now(IST) or end <= start:
        raise ValueError("Choose a future pickup and a return after pickup.")
    minutes = (end - start) // timedelta(minutes=1)
    return start.strftime("%Y-%m-%d %H:%M"), end.strftime("%Y-%m-%d %H:%M"), (minutes + 1439) // 1440


OVERLAP = """SELECT 1 FROM booking_history r WHERE r.vehicle=f.id AND r.status IN ('pending','approved')
             AND r.pickup < ? AND (r.dropoff > ? OR (r.status='approved' AND r.dropoff <= strftime('%Y-%m-%d %H:%M','now','+330 minutes')))"""


def quotes(db, city, pickup, dropoff, body="", gearbox="", budget=None):
    start, end, days = window(pickup, dropoff)
    if budget is not None and budget <= 0:
        raise ValueError("Trip budget must be positive.")
    return db.execute(f"""SELECT f.*, f.daily * ? AS total FROM fleet f
        WHERE city=? COLLATE NOCASE AND (?='' OR body=? COLLATE NOCASE)
        AND (?='' OR gearbox=? COLLATE NOCASE) AND (? IS NULL OR f.daily * ? <= ?)
        AND NOT EXISTS ({OVERLAP}) ORDER BY total, id""",
        (days, city, body, body, gearbox, gearbox, budget, days, budget, end, start)).fetchall()


def mobile_number(value):
    number = re.sub(r"[ ()-]", "", value.strip())
    if re.fullmatch(r"[6-9][0-9]{9}", number):
        return "+91" + number
    if re.fullmatch(r"91[6-9][0-9]{9}", number):
        return "+" + number
    if re.fullmatch(r"\+[1-9][0-9]{7,14}", number) and (
            not number.startswith("+91") or re.fullmatch(r"\+91[6-9][0-9]{9}", number)):
        return number
    raise ValueError("Enter a 10-digit Indian mobile number or an international number with its country code.")


def request(db, alias, vehicle, pickup, dropoff, telegram=None, web=None, phone=""):
    contact = mobile_number(phone) if phone or telegram or web else None
    if not alias.strip():
        raise ValueError("Enter a renter alias.")
    start, end, days = window(pickup, dropoff)
    with db:
        db.execute("BEGIN IMMEDIATE")
        if web:
            prior = db.execute("SELECT booking FROM web_requests WHERE session=? AND token=?", web).fetchone()
            if prior:
                return prior[0]
        existing = db.execute("""SELECT 1 FROM booking_history WHERE status IN ('pending','approved')
            AND (phone=? OR session=? OR chat=?)""",
            (contact, web[0] if web else None, telegram[0] if telegram else None)).fetchone()
        if existing:
            raise ValueError("You already have an open booking. Check My bookings and return your approved car before requesting another.")
        row = db.execute(f"""INSERT INTO requests(alias,vehicle,pickup,dropoff,total)
            SELECT ?,f.id,?,?,daily*? FROM fleet f WHERE f.id=? AND NOT EXISTS ({OVERLAP})""",
            (alias.strip(), start, end, days, vehicle, end, start))
        if row.rowcount != 1:
            raise ValueError("Car unavailable. Search again for alternatives.")
        if contact:
            db.execute("INSERT INTO booking_contacts VALUES (?,?)", (row.lastrowid, contact))
        if web is not None:
            db.execute("INSERT INTO web_requests VALUES (?,?,?)", (row.lastrowid, *web))
        if telegram is not None:
            db.execute("INSERT INTO telegram_requests(booking,chat,update_id) VALUES (?,?,?)",
                       (row.lastrowid, *telegram))
        return row.lastrowid


def decide(db, number, approve):
    with db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT * FROM requests WHERE id=?", (number,)).fetchone()
        if row is None or row["status"] != "pending":
            raise ValueError("Choose a pending request.")
        if approve:
            window(row["pickup"], row["dropoff"])
            other = db.execute("""SELECT 1 FROM booking_history a JOIN booking_history b
                ON (a.phone=b.phone OR a.session=b.session OR a.chat=b.chat)
                WHERE a.id=? AND b.id<>a.id AND b.status='approved'""", (number,)).fetchone()
            if other:
                raise ValueError("This renter already has an approved car to return.")
            conflict = db.execute(f"SELECT 1 FROM fleet f WHERE f.id=? AND EXISTS ({OVERLAP} AND r.id<>? AND (r.status='approved' OR r.id<?))",
                                  (row["vehicle"], row["dropoff"], row["pickup"], number, number)).fetchone()
            if conflict:
                raise ValueError("Booking conflict. Request is still pending. Search for another car.")
        status = "approved" if approve else "declined"
        db.execute("UPDATE requests SET status=? WHERE id=?", (status, number))
        return status

def return_car(db, number, *, session=None, chat=None, owner=False):
    with db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("""SELECT status FROM booking_history WHERE id=?
            AND (? OR session=? OR chat=?)""", (number, owner, session, chat)).fetchone()
        if row is None or row["status"] not in ("approved", "returned"):
            raise ValueError("Choose an approved booking from My bookings.")
        if row["status"] == "approved":
            db.execute("INSERT INTO rental_returns VALUES (?,?)",
                       (number, datetime.now(IST).isoformat(timespec="seconds")))
    return "returned"


def cancel_booking(db, number, *, session=None, chat=None):
    with db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT status FROM booking_history WHERE id=? AND (session=? OR chat=?)", (number, session, chat)).fetchone()
        if row is None or row["status"] not in ("pending", "cancelled"):
            raise ValueError("Choose your own pending booking. Approved rentals require owner assistance or return after handover.")
        if row["status"] == "pending":
            db.execute("UPDATE requests SET status='declined' WHERE id=? AND status='pending'", (number,))
            db.execute("INSERT INTO rental_cancellations VALUES (?,?)", (number, datetime.now(IST).isoformat(timespec="seconds")))
    return "cancelled"

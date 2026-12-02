"""Telegram rental desk. Start from the project directory with python bot.py."""
import os
import smtplib
from email.message import EmailMessage
from pathlib import Path

import gspread
import requests
from dotenv import load_dotenv

from rentals import IST, connect, decide, local_time, quotes, request, window
from datetime import datetime

ROOT = Path(__file__).resolve().parent
HELP = ("Use /rates or /quote CITY | PICKUP | RETURN. Use YYYY-MM-DD HH:MM IST. "
        "Request a car with /rent ALIAS | CAR-ID | PICKUP | RETURN.")


def setup(db):
    db.execute("""CREATE TABLE IF NOT EXISTS telegram_requests (
        booking INTEGER PRIMARY KEY, chat INTEGER, update_id INTEGER UNIQUE,
        sheet_done INTEGER DEFAULT 0, mail_done INTEGER DEFAULT 0, notified INTEGER DEFAULT 0)""")
    db.execute("CREATE TABLE IF NOT EXISTS telegram_cursor (id INTEGER PRIMARY KEY, offset INTEGER)")
    db.execute("""CREATE TABLE IF NOT EXISTS rental_drafts (
        chat INTEGER PRIMARY KEY, vehicle TEXT, pickup TEXT, dropoff TEXT, alias TEXT)""")


def choices(db, chat, message):
    buttons = []
    if message in ("Browse cars", "/cars"):
        buttons = [f"Book {r['id']} {r['model']}" for r in db.execute("SELECT * FROM fleet ORDER BY daily")]
    draft = db.execute("SELECT alias FROM rental_drafts WHERE chat=?", (chat,)).fetchone()
    if draft and draft["alias"]:
        buttons.append("Submit request")
    buttons.extend(["Browse cars", "My bookings"])
    return {"keyboard": [[label] for label in buttons], "resize_keyboard": True}


def route(db, chat, owner, update_id, message, send, sheet, mail):
    command, _, args = message.strip().partition(" ")
    if message in ("/start", "Browse cars", "/cars"):
        with db:
            db.execute("DELETE FROM rental_drafts WHERE chat=?", (chat,))
        if message == "/start":
            return "Welcome to AutoMate AI. Tap Browse cars to see the demo fleet and daily rates."
        return "\n\n".join(f"{r['model']} ({r['id']}) — INR {r['daily']}/day\n"
                           f"{r['city']} · {r['body']} · {r['gearbox']}"
                           for r in db.execute("SELECT * FROM fleet ORDER BY daily"))
    if message == "My bookings":
        rows = db.execute("""SELECT r.* FROM requests r JOIN telegram_requests t ON r.id=t.booking
            WHERE t.chat=? ORDER BY r.id DESC LIMIT 10""", (chat,))
        return "\n".join(f"#{r['id']} {r['vehicle']} · {r['status']} · {r['pickup']} to {r['dropoff']} · INR {r['total']}"
                         for r in rows) or "You have no booking requests yet."
    if command == "Book" and args:
        car = db.execute("SELECT * FROM fleet WHERE id=?", (args.split()[0],)).fetchone()
        if not car:
            return "Choose a car from Browse cars."
        with db:
            db.execute("INSERT OR REPLACE INTO rental_drafts(chat,vehicle) VALUES (?,?)", (chat, car["id"]))
        return f"{car['model']} selected. Enter pickup in YYYY-MM-DD HH:MM format (IST)."
    draft = db.execute("SELECT * FROM rental_drafts WHERE chat=?", (chat,)).fetchone()
    if draft and not message.startswith("/"):
        with db:
            if not draft["pickup"]:
                if local_time(message) <= datetime.now(IST):
                    return "Enter a future pickup time."
                db.execute("UPDATE rental_drafts SET pickup=? WHERE chat=?", (message, chat))
                return "Enter return time in YYYY-MM-DD HH:MM format (IST)."
            if not draft["dropoff"]:
                car = db.execute("SELECT * FROM fleet WHERE id=?", (draft["vehicle"],)).fetchone()
                rows = quotes(db, car["city"], draft["pickup"], message)
                if car["id"] not in {r["id"] for r in rows}:
                    return "Already booked for these dates. Tap Browse cars to choose again."
                _, _, days = window(draft["pickup"], message)
                db.execute("UPDATE rental_drafts SET dropoff=? WHERE chat=?", (message, chat))
                return f"{car['model']}: INR {car['daily'] * days} base hire for {days} day(s). Enter your name or alias."
            if not draft["alias"]:
                if not message.strip() or "|" in message:
                    return "Enter a name or alias without a pipe character."
                db.execute("UPDATE rental_drafts SET alias=? WHERE chat=?", (message.strip(), chat))
                return f"{draft['vehicle']} from {draft['pickup']} to {draft['dropoff']} IST. Tap Submit request for owner review."
        if message != "Submit request":
            return "Tap Submit request or Browse cars to start again."
        args = " | ".join(draft[k] for k in ("alias", "vehicle", "pickup", "dropoff"))
        command = "/rent"
    if command == "/myid":
        return str(chat)
    if command == "/rates":
        return "\n".join(f"{r['id']} {r['model']}: INR {r['daily']}/day"
                          for r in db.execute("SELECT * FROM fleet ORDER BY daily"))
    if command == "/quote":
        city, start, end = [v.strip() for v in args.split("|")]
        rows = quotes(db, city, start, end)
        return "\n".join(f"{r['id']} {r['model']}: INR {r['total']} base hire" for r in rows) or "No available cars."
    if command == "/rent":
        alias, car, start, end = [v.strip() for v in args.split("|")]
        existing = db.execute("SELECT booking FROM telegram_requests WHERE update_id=?", (update_id,)).fetchone()
        if existing:
            number = existing[0]
        else:
            number = request(db, alias, car.upper(), start, end, telegram=(chat, update_id))
        total = db.execute("SELECT total FROM requests WHERE id=?", (number,)).fetchone()[0]
        send(owner, f"#{number}: {alias}, {car}, {start} to {end}, INR {total} base. /approve {number} or /decline {number}")
        with db:
            db.execute("DELETE FROM rental_drafts WHERE chat=?", (chat,))
        return f"Request #{number} submitted for owner review."
    if command in ("/approve", "/decline", "/promo"):
        if chat != owner:
            return "Owner access required."
        if command == "/promo":
            return f"Draft for review: Planning a Vizag trip? Ask about {args or 'weekend rentals'}. Subject to availability."
        number = int(args)
        row = db.execute("""SELECT r.*, t.chat,t.sheet_done,t.mail_done,t.notified
            FROM requests r JOIN telegram_requests t ON r.id=t.booking WHERE r.id=?""", (number,)).fetchone()
        if row is None:
            return "Unknown Telegram rental request."
        status = "approved" if command == "/approve" else "declined"
        if row["status"] == "pending":
            decide(db, number, status == "approved")
        elif row["status"] != status:
            return f"Already {row['status']}."
        detail = f"Rental #{number} {status}: {row['vehicle']}, {row['pickup']} to {row['dropoff']} IST."
        if status == "approved":
            detail += f" Demo invoice: INR {row['total']} base hire."
        def finish(column):
            with db:
                db.execute(f"UPDATE telegram_requests SET {column}=1 WHERE booking=?", (number,))
        if not row["notified"]:
            send(row["chat"], detail)
            finish("notified")
        if status == "approved" and not row["sheet_done"]:
            sheet(row)
            finish("sheet_done")
        if status == "approved" and not row["mail_done"]:
            mail(detail)
            finish("mail_done")
        return detail
    return HELP


def write_sheet(row):
    tab = gspread.service_account(filename=os.environ["GOOGLE_APPLICATION_CREDENTIALS"]).open_by_key(
        os.environ["AUTOMATE_SHEET_ID"]).worksheet("Rentals")
    key = f"RENT-{row['id']}"
    if key not in tab.col_values(1):
        tab.append_row([key, row["alias"], row["vehicle"], row["pickup"], row["dropoff"], row["total"]],
                       value_input_option="RAW")


def email_invoice(detail):
    message = EmailMessage()
    message["From"] = os.environ["GMAIL_ADDRESS"]
    message["To"] = os.environ["OWNER_EMAIL"]
    message["Subject"] = "AutoMate AI rental invoice"
    message.set_content(detail)
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=20) as client:
        client.login(message["From"], os.environ["GMAIL_APP_PASSWORD"])
        client.send_message(message)


def main():
    load_dotenv(ROOT / ".env")
    owner = int(os.environ["OWNER_CHAT_ID"])
    url = "https://api.telegram.org/bot" + os.environ["TELEGRAM_BOT_TOKEN"] + "/"
    def api(method, **params):
        response = requests.post(url + method, json=params, timeout=40)
        if not response.ok:
            raise RuntimeError(f"Telegram {method} failed (HTTP {response.status_code}).")
        return response.json()["result"]
    def send(chat, text):
        api("sendMessage", chat_id=chat, text=text)
    folder = ROOT / "local"
    folder.mkdir(exist_ok=True)
    db = connect(folder / "rental-demo.sqlite3")
    setup(db)
    while True:
        cursor = db.execute("SELECT offset FROM telegram_cursor WHERE id=1").fetchone()
        for update in api("getUpdates", offset=cursor[0] if cursor else 0, timeout=25):
            msg = update.get("message", {})
            if msg.get("chat", {}).get("type") == "private" and "text" in msg:
                chat = msg["chat"]["id"]
                try:
                    reply = route(db, chat, owner, update["update_id"], msg["text"], send, write_sheet, email_invoice)
                except ValueError as error:
                    reply = f"Check request details: {error}. {HELP}"
                except Exception as error:
                    print("Integration error:", type(error).__name__)
                    reply = "Delivery incomplete. Retry the command after checking service configuration."
                api("sendMessage", chat_id=chat, text=reply, reply_markup=choices(db, chat, msg["text"]))
            with db:
                db.execute("INSERT OR REPLACE INTO telegram_cursor VALUES (1,?)", (update["update_id"] + 1,))


if __name__ == "__main__":
    main()

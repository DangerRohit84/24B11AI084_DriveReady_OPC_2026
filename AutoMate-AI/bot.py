"""Telegram rental desk. Start from the project directory with python bot.py."""
from collections import OrderedDict
import os
import re
import smtplib
from email.message import EmailMessage
from pathlib import Path

from sheet_sync import write_sheet
import requests
from dotenv import load_dotenv

from rentals import cancel_booking, return_car, BRANDS, IST, connect, decide, mobile_number, local_time, quotes, request, window
from datetime import date, datetime, timedelta

ROOT = Path(__file__).resolve().parent
HELP = ("Use /rates or /quote CITY | PICKUP | RETURN. Use YYYY-MM-DD HH:MM IST. "
        "Ask about the fleet with /ask QUESTION. Request a car with /rent ALIAS | CAR-ID | PICKUP | RETURN.")


def setup(db):
    db.execute("CREATE TABLE IF NOT EXISTS date_picker(chat INTEGER PRIMARY KEY, day TEXT)")
    db.execute("CREATE TABLE IF NOT EXISTS renter_contacts(chat INTEGER PRIMARY KEY, phone TEXT)")
    db.execute("CREATE TABLE IF NOT EXISTS telegram_cursor (id INTEGER PRIMARY KEY, offset INTEGER)")
    db.execute("""CREATE TABLE IF NOT EXISTS rental_drafts (
        chat INTEGER PRIMARY KEY, vehicle TEXT, pickup TEXT, dropoff TEXT, alias TEXT)""")


def choices(db, chat, message):
    buttons = []
    if message in ("Browse cars", "/cars"):
        buttons = [f"Book {r['id']} {r['model']}" for r in db.execute("SELECT * FROM fleet ORDER BY daily DESC,id")]
    draft = db.execute("SELECT * FROM rental_drafts WHERE chat=?", (chat,)).fetchone()
    rows = []
    if draft and not draft["dropoff"]:
        chosen = db.execute("SELECT day FROM date_picker WHERE chat=?", (chat,)).fetchone()
        if chosen:
            times = [f"{hour:02}:00" for hour in range(24)]
            rows = [times[i:i+4] for i in range(0,24,4)]
            rows.append(["Choose another date"])
        else:
            start = date.fromisoformat(draft["pickup"][:10]) if draft["pickup"] else datetime.now(IST).date()
            if message.startswith("Dates from "):
                try:
                    start = date.fromisoformat(message[11:])
                except ValueError:
                    pass
            days = [(start+timedelta(days=i)).isoformat() for i in range(7)]
            rows = [days[i:i+3] for i in range(0,7,3)]
            rows.append([f"Dates from {(start+timedelta(days=7)).isoformat()}"])
    if draft and draft["alias"]:
        if db.execute("SELECT 1 FROM renter_contacts WHERE chat=?", (chat,)).fetchone():
            buttons.append("Submit request")
        else:
            rows.append([{"text":"Share my mobile number", "request_contact":True}])
    if message.startswith("Cancel car #"):
        buttons.append("Confirm cancel #" + message.removeprefix("Cancel car #"))
    if message == "My bookings":
        buttons.extend(f"Cancel car #{row[0]}" for row in db.execute("SELECT id FROM booking_history WHERE chat=? AND status='pending' ORDER BY id DESC", (chat,)))
        buttons.extend(f"Return car #{row[0]}" for row in db.execute(
            "SELECT id FROM booking_history WHERE chat=? AND status='approved' ORDER BY id DESC", (chat,)))
    buttons.extend(["Browse cars", "My bookings"])
    return {"keyboard": rows + [[label] for label in buttons], "resize_keyboard": True}


# Keep conversational context bounded and separate from persisted renter contact data.
recent_advice = OrderedDict()


def renter_advice(db, chat, question, draft):
    from rental_chat import answer, named_cars
    previous_car, previous_exchange = recent_advice.get(chat, ("", ""))
    named = named_cars(question)
    vehicle = named[0]["id"] if len(named) == 1 else draft["vehicle"] if draft else previous_car
    args = {"channel":"telegram", "question":question, "vehicle":vehicle, "context":previous_exchange}
    if draft and draft["pickup"] and draft["dropoff"]:
        args.update(pickup=draft["pickup"], dropoff=draft["dropoff"])
    reply = answer(db, args)
    recent_advice[chat] = (vehicle, question[:250] + " | " + reply[:550])
    recent_advice.move_to_end(chat)
    if len(recent_advice) > 256:
        recent_advice.popitem(last=False)
    return reply.replace(r"\*", "*").replace("*", "")[:3990]


def open_booking_notice(db, chat, phone=None):
    rows = db.execute("""SELECT id,vehicle,status,chat FROM booking_history
        WHERE status IN ('pending','approved') AND (chat=? OR phone=?)
        ORDER BY id DESC""", (chat, phone)).fetchall()
    if not rows:
        return None
    lines = ["You already have an open booking. Only one rental request is allowed at a time."]
    for row in rows:
        if row["chat"] != chat:
            lines.append("An open request is linked to the supplied mobile number. Check the original booking channel or contact the owner.")
            continue
        if row["status"] == "pending":
            action = "Tap My bookings, then Cancel car to withdraw it."
        else:
            action = "After handing back the car, select Return car in My bookings."
        lines.append(f"#{row['id']} {row['vehicle']} - {row['status']}. {action}")
    lines.append("Tap My bookings to view your Telegram booking history.")
    return "\n".join(lines)


def route(db, chat, owner, update_id, message, send, sheet, mail):
    command, _, args = message.strip().partition(" ")
    if (command == "Book" and args) or (command == "/start" and args.startswith("trip_")):
        notice = open_booking_notice(db, chat)
        if notice:
            return notice
    if command == "/start" and args.startswith("trip_"):
        _, vehicle, pickup, dropoff = args.split("_")
        start, end = [datetime.strptime(v,"%Y%m%d%H%M").strftime("%Y-%m-%d %H:%M") for v in (pickup,dropoff)]
        matches = quotes(db, "Vizag", start, end)
        match = next((r for r in matches if r["id"] == vehicle), None)
        if not match:
            return "This car is unavailable for the selected dates. Tap Browse cars."
        with db:
            db.execute("INSERT OR REPLACE INTO rental_drafts(chat,vehicle,pickup,dropoff) VALUES(?,?,?,?)",(chat,vehicle,start,end))
        return f"{match['model']} · {start} to {end} IST · INR {match['total']} base hire. Enter your name or alias."
    if message in ("/start", "Browse cars", "/cars"):
        with db:
            db.execute("DELETE FROM rental_drafts WHERE chat=?", (chat,))
        if message == "/start":
            return "Welcome to AutoMate AI. Tap Browse cars to see the demo fleet and daily rates."
        return "\n\n".join(f"{BRANDS.get(r['id'], '')} {r['model']} ({r['id']}) — INR {r['daily']}/day\n"
                           f"{r['city']} · {r['body']} · {r['gearbox']}"
                           for r in db.execute("SELECT * FROM fleet ORDER BY daily DESC,id"))
    if message.startswith("Cancel car #"):
        number = int(message.removeprefix("Cancel car #"))
        row = db.execute("SELECT status FROM booking_history WHERE id=? AND chat=?", (number, chat)).fetchone()
        if not row or row["status"] != "pending":
            return "Choose your own pending booking from My bookings."
        return f"Cancel request #{number}? Tap Confirm cancel #{number} to withdraw it, or My bookings to go back."
    if message.startswith("Confirm cancel #"):
        number = int(message.removeprefix("Confirm cancel #"))
        cancel_booking(db, number, chat=chat)
        return f"Booking #{number} cancelled. Open My bookings or Browse cars."
    if message.startswith("Return car #"):
        number = int(message.removeprefix("Return car #"))
        return_car(db, number, chat=chat)
        return f"Booking #{number} returned."
    if message == "My bookings":
        rows = db.execute("""SELECT * FROM booking_history WHERE chat=? ORDER BY id DESC LIMIT 10""", (chat,))
        return "\n".join(f"#{r['id']} {r['vehicle']} · {r['status']} · {r['pickup']} to {r['dropoff']} · INR {r['total']}"
                         for r in rows) or "You have no booking requests yet."
    if command == "Book" and args:
        car = db.execute("SELECT * FROM fleet WHERE id=?", (args.split()[0],)).fetchone()
        if not car:
            return "Choose a car from Browse cars."
        with db:
            db.execute("DELETE FROM date_picker WHERE chat=?", (chat,))
            db.execute("INSERT OR REPLACE INTO rental_drafts(chat,vehicle) VALUES (?,?)", (chat, car["id"]))
        return f"{car['model']} selected. Tap your pickup date (IST)."
    draft = db.execute("SELECT * FROM rental_drafts WHERE chat=?", (chat,)).fetchone()
    if command == "/ask":
        return renter_advice(db, chat, args, draft) if args.strip() else "What would you like to know about your rental?"
    if draft and not message.startswith("/") and (message.rstrip().endswith("?") or
            re.match(r"^(what|which|why|how|who|when|where|can I|does|is it|tell me about)\b", message, re.I)):
        return renter_advice(db, chat, message, draft)
    if draft and not message.startswith("/"):
        with db:
            if not draft["dropoff"]:
                if message.startswith("Dates from "):
                    date.fromisoformat(message[11:])
                    return "Choose a date below."
                if message == "Choose another date":
                    db.execute("DELETE FROM date_picker WHERE chat=?", (chat,))
                    return "Choose a date below."
                if len(message) == 10:
                    day = date.fromisoformat(message)
                    db.execute("INSERT OR REPLACE INTO date_picker VALUES (?,?)",(chat,day.isoformat()))
                    return "Tap a time (IST)."
                if len(message) == 5:
                    chosen = db.execute("SELECT day FROM date_picker WHERE chat=?", (chat,)).fetchone()
                    if chosen:
                        message = chosen[0] + " " + message
            if not draft["pickup"]:
                if local_time(message) <= datetime.now(IST):
                    return "Enter a future pickup time."
                db.execute("UPDATE rental_drafts SET pickup=? WHERE chat=?", (message, chat))
                db.execute("DELETE FROM date_picker WHERE chat=?", (chat,))
                return "Tap your return date (IST)."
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
                return f"{draft['vehicle']} from {draft['pickup']} to {draft['dropoff']} IST. Share or type your mobile number so the owner can contact you about pickup."
        if message != "Submit request":
            phone = mobile_number(message)
            with db:
                db.execute("INSERT OR REPLACE INTO renter_contacts VALUES (?,?)", (chat, phone))
            return "Mobile number received. Tap Submit request for owner review."
        args = " | ".join(draft[k] for k in ("alias", "vehicle", "pickup", "dropoff"))
        command = "/rent"
    if command == "/myid":
        return str(chat)
    if command == "/rates":
        return "\n".join(f"{r['id']} {r['model']}: INR {r['daily']}/day"
                          for r in db.execute("SELECT * FROM fleet ORDER BY daily DESC,id"))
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
            contact = db.execute("SELECT phone FROM renter_contacts WHERE chat=?", (chat,)).fetchone()
            notice = open_booking_notice(db, chat, mobile_number(contact[0]) if contact else None)
            if notice:
                with db:
                    db.execute("DELETE FROM rental_drafts WHERE chat=?", (chat,))
                    db.execute("DELETE FROM date_picker WHERE chat=?", (chat,))
                    db.execute("DELETE FROM renter_contacts WHERE chat=?", (chat,))
                return notice
            if not contact:
                window(start, end)
                with db:
                    db.execute("INSERT OR REPLACE INTO rental_drafts VALUES (?,?,?,?,?)", (chat, car.upper(), start, end, alias))
                return "Share or type your mobile number for pickup communication, then tap Submit request."
            number = request(db, alias, car.upper(), start, end, telegram=(chat, update_id), phone=contact[0])
        total = db.execute("SELECT total FROM requests WHERE id=?", (number,)).fetchone()[0]
        contact = db.execute("SELECT phone FROM renter_contacts WHERE chat=?", (chat,)).fetchone()
        phone = f" Contact: {contact[0]}." if contact else ""
        if owner > 0:
            send(owner, f"#{number}: {alias}, {car}, {start} to {end}, INR {total} base.{phone} /approve {number} or /decline {number}")
        with db:
            db.execute("DELETE FROM rental_drafts WHERE chat=?", (chat,))
            db.execute("DELETE FROM renter_contacts WHERE chat=?", (chat,))
        return f"Request #{number} submitted for owner review."
    if command == "/pending":
        if chat != owner:
            return "Owner access required."
        rows = db.execute("SELECT r.*,c.phone FROM requests r LEFT JOIN booking_contacts c ON c.booking=r.id WHERE status='pending' ORDER BY id DESC LIMIT 20")
        return "\n".join(f"#{r['id']} {r['alias']} | {r['vehicle']} | {r['pickup']} to {r['dropoff']} | {r['phone'] or 'No contact recorded'}" for r in rows) or "No pending bookings."
    if command in ("/approve", "/decline", "/promo"):
        if chat != owner:
            return "Owner access required."
        if command == "/promo":
            return f"Draft for review: Planning a Vizag trip? Ask about {args or 'weekend rentals'}. Subject to availability."
        number = int(args)
        with db:
            db.execute("""INSERT OR IGNORE INTO telegram_requests(booking)
                SELECT booking FROM web_requests WHERE booking=?""", (number,))
        row = db.execute("""SELECT r.*, t.chat,t.sheet_done,t.mail_done,t.notified
            FROM requests r JOIN telegram_requests t ON r.id=t.booking WHERE r.id=?""", (number,)).fetchone()
        if row is None:
            return "Unknown rental request."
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
        if row["chat"] is not None and not row["notified"]:
            send(row["chat"], detail)
            finish("notified")
        if status == "approved" and not row["sheet_done"]:
            if sheet(row) is False:
                detail += " Google Sheets sync pending configuration."
            else:
                finish("sheet_done")
        if status == "approved" and not row["mail_done"]:
            if mail(detail) is False:
                detail += " Owner email pending configuration."
            else:
                finish("mail_done")
        return detail
    if not command.startswith("/") and message.strip():
        return renter_advice(db, chat, message, draft)
    return HELP


def email_invoice(detail):
    if not all(os.getenv(key) for key in ("GMAIL_ADDRESS", "OWNER_EMAIL", "GMAIL_APP_PASSWORD")):
        return False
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
    owner = int(os.getenv("OWNER_CHAT_ID") or 0)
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
            if msg.get("chat", {}).get("type") == "private" and "contact" in msg:
                chat = msg["chat"]["id"]
                if msg["contact"].get("user_id") == chat:
                    with db:
                        db.execute("INSERT OR REPLACE INTO renter_contacts VALUES (?,?)",
                                   (chat,"+" + msg["contact"]["phone_number"].lstrip("+")))
                    api("sendMessage", chat_id=chat, text="Mobile number received. Tap Submit request to continue.", reply_markup=choices(db, chat, ""))
            elif msg.get("chat", {}).get("type") == "private" and "text" in msg:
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

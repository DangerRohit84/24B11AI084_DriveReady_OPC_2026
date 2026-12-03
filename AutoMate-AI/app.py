"""AutoMate AI rental operator console. All demo times use IST."""
import argparse
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

from rentals import IST, connect, decide, mobile_number, quotes, request, window

ROOT = Path(__file__).resolve().parent


def show_quote(row, days, distance=None):
    # Fictional terms for the guided demo fleet.
    included = days * 120
    deposit = 2000
    base = row["total"]
    print(f"{row['id']}  {row['model']} | {days} day(s) x INR {row['daily']} = INR {base} base")
    print(f"  {included} km included; additional distance INR 10/km. Fuel and tolls paid by renter.")
    print(f"  Refundable deposit INR {deposit}; base plus deposit at pickup INR {base + deposit}.")
    if distance is not None:
        extra = max(0, distance - included) * 10
        print(f"  For {distance} km: INR {base} base + INR {extra} distance = INR {base + extra} estimated hire.")


def demo(db):
    today = datetime.now(IST)
    days_to_friday = (4 - today.weekday()) % 7 or 7
    friday = (today + timedelta(days=days_to_friday)).replace(hour=18, minute=0)
    start, end = [day.strftime("%Y-%m-%d %H:%M") for day in (friday, friday + timedelta(days=2))]
    print(f"Renter: Automatic hatchback in Vizag, {start} to {end}. I expect to drive 300 km.")
    matches = quotes(db, "Vizag", start, end, "hatchback", "automatic")
    for row in matches:
        show_quote(row, 2, 300)
    number = request(db, "Demo renter", matches[0]["id"], start, end)
    print(f"Demo owner approves request #{number}: {decide(db, number, True)}.")
    remaining = quotes(db, "Vizag", start, end, "hatchback", "automatic")
    print("Second renter, same dates. Available:", ", ".join(row["model"] for row in remaining))


def intake(db, ai=False, message=None):
    defaults = {}
    if ai:
        from rental_intake import extract
        defaults = extract(message or input("Renter enquiry: "))

    def field(label, key):
        value = defaults.get(key)
        prompt = f"{label} [{value}]: " if value else f"{label}: "
        return input(prompt).strip() or str(value or "")

    city = field("Pickup city", "city")
    pickup = field("Pickup (YYYY-MM-DD HH:MM IST)", "pickup")
    dropoff = field("Return (YYYY-MM-DD HH:MM IST)", "dropoff")
    body = field("Body style (blank for any)", "body")
    gearbox = field("Transmission (blank for any)", "gearbox")
    budget = field("Maximum base hire in INR (optional)", "budget")
    matches = quotes(db, city, pickup, dropoff, body, gearbox, int(budget) if budget else None)
    if not matches:
        print("No available car matches this trip and budget.")
        return
    km = input("Planned kilometres (Enter if unknown): ").strip()
    distance = int(km) if km else None
    if distance is not None and distance < 0:
        raise ValueError("Distance must be zero or greater.")
    _, _, days = window(pickup, dropoff)
    for row in matches:
        show_quote(row, days, distance)
    chosen = input("Car ID to request, or Enter to finish: ").strip().upper()
    if not chosen:
        return
    if chosen not in {row["id"] for row in matches}:
        raise ValueError("Choose a car from the quoted list.")
    alias = input("Renter alias for the request: ")
    number = request(db, alias, chosen, pickup, dropoff, phone=mobile_number(input("Contact mobile number: ")))
    print(f"Request #{number} pending owner review.")
    return number


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=ROOT / "local" / "rental-demo.sqlite3")
    cmds = parser.add_subparsers(dest="action", required=True)
    new = cmds.add_parser("new")
    new.add_argument("--ai", action="store_true", help="Extract trip preferences using Groq")
    team = cmds.add_parser("team", help="Open the Day 8 rental staff console")
    team.add_argument("--ai", action="store_true", help="Use Groq to prefill rental requests")
    cmds.add_parser("bookings")
    cmds.add_parser("demo", help="Walk through a fictional weekend booking in memory")
    for name in ["approve", "decline"]:
        cmds.add_parser(name).add_argument("id", type=int)
    args = parser.parse_args()
    if args.action != "demo":
        args.db.parent.mkdir(exist_ok=True, parents=True)
    db = connect(":memory:" if args.action == "demo" else args.db)
    print("AutoMate AI | Fictional Vizag rental fleet | IST")
    try:
        if args.action == "demo":
            demo(db)
        elif args.action == "team":
            from rental_team import run
            run(db, intake, args.ai)
        elif args.action == "new":
            intake(db, args.ai)
        elif args.action == "bookings":
            rows = db.execute("SELECT r.*,c.phone FROM requests r LEFT JOIN booking_contacts c ON c.booking=r.id ORDER BY pickup,id").fetchall()
            for row in rows:
                print(f"#{row['id']} {row['status']} | {row['alias']} | {row['vehicle']} | "
                      f"{row['pickup']} to {row['dropoff']} | INR {row['total']} | {row['phone'] or 'No contact recorded'}")
            if not rows:
                print("No booking requests yet.")
        else:
            print(f"Request #{args.id}: {decide(db, args.id, args.action == 'approve')}")
    except (ValueError, sqlite3.Error) as error:
        parser.exit(1, f"{error}\n")
    finally:
        db.close()


if __name__ == "__main__":
    main()

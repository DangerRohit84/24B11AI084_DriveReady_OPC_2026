"""AutoMate AI rental operator console. All demo times use IST."""
import argparse
import sqlite3
from pathlib import Path

from rentals import connect, decide, quotes, request

ROOT = Path(__file__).resolve().parent


def intake(db, ai=False):
    defaults = {}
    if ai:
        from rental_intake import extract
        defaults = extract(input("Renter enquiry: "))

    def field(label, key):
        value = defaults.get(key)
        prompt = f"{label} [{value}]: " if value else f"{label}: "
        return input(prompt).strip() or str(value or "")

    city = field("Pickup city", "city")
    pickup = field("Pickup (YYYY-MM-DD HH:MM IST)", "pickup")
    dropoff = field("Return (YYYY-MM-DD HH:MM IST)", "dropoff")
    body = field("Body style (blank for any)", "body")
    gearbox = field("Transmission (blank for any)", "gearbox")
    budget = field("Maximum trip price in INR (optional)", "budget")
    matches = quotes(db, city, pickup, dropoff, body, gearbox, int(budget) if budget else None)
    if not matches:
        print("No available car matches this trip and budget.")
        return
    for row in matches:
        print(f"{row['id']}  {row['model']}  INR {row['total']} for the trip (INR {row['daily']}/day)")
    chosen = input("Car ID to request, or Enter to finish: ").strip().upper()
    if not chosen:
        return
    if chosen not in {row["id"] for row in matches}:
        raise ValueError("Choose a car from the quoted list.")
    alias = input("Renter alias for the request: ")
    number = request(db, alias, chosen, pickup, dropoff)
    print(f"Request #{number} pending owner review.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=ROOT / "local" / "rental-demo.sqlite3")
    cmds = parser.add_subparsers(dest="action", required=True)
    new = cmds.add_parser("new")
    new.add_argument("--ai", action="store_true", help="Extract trip preferences using Groq")
    cmds.add_parser("bookings")
    for name in ["approve", "decline"]:
        cmds.add_parser(name).add_argument("id", type=int)
    args = parser.parse_args()
    args.db.parent.mkdir(exist_ok=True, parents=True)
    db = connect(args.db)
    print("AutoMate AI | Fictional Vizag rental fleet | IST")
    try:
        if args.action == "new":
            intake(db, args.ai)
        elif args.action == "bookings":
            rows = db.execute("SELECT * FROM requests ORDER BY pickup,id").fetchall()
            for row in rows:
                print(f"#{row['id']} {row['status']} | {row['alias']} | {row['vehicle']} | "
                      f"{row['pickup']} to {row['dropoff']} | INR {row['total']}")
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

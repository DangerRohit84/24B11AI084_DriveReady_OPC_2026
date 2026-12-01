"""AutoMate AI dealership staff console."""
import argparse
import sqlite3
from datetime import date, timedelta
from pathlib import Path

from openai import OpenAIError

from agent import ROOT, Needs, draft_reply, encode_needs, model_suggestion
from dealer_tools import inventory, emi, sync_approved


def ask(label, default=""):
    value = input(f"{label} [{default}]: " if default else f"{label}: ").strip()
    return value or default


def intake(db, args):
    name = ask("Buyer name or alias")
    enquiry = ask("Buyer enquiry")
    if not name or not enquiry:
        raise ValueError("A buyer alias and enquiry are required.")
    needs = Needs()
    if args.ai:
        try:
            needs = model_suggestion(enquiry)
        except (OpenAIError, ValueError, TypeError, IndexError):
            print("Model intake unavailable. Enter the requirements below.")
    print("Confirm requirements. Use - to clear a suggested preference.")
    budget = int(ask("Maximum budget in INR", str(needs.budget_inr or "")))
    values = {}
    for field in ("body_type", "fuel_type", "transmission", "location", "timeline"):
        value = ask(field.replace("_", " "), getattr(needs, field))
        values[field] = "" if value == "-" else value
    needs = Needs(budget_inr=budget, **values)
    matches, source = inventory(needs, args.inventory, args.sheet)
    print(source)
    draft = draft_reply(matches)
    print(draft)
    if ask("Has the buyer consented to storing this enquiry? Type yes").lower() != "yes":
        print("Enquiry closed without saving.")
        return
    follow_up = date.fromisoformat(ask("Follow-up date", str(date.today() + timedelta(days=1))))
    with db:
        lead = db.execute("INSERT INTO leads (name,enquiry,needs,draft,due,source) "
                          "VALUES (?,?,?,?,?,?)", (name, enquiry, encode_needs(needs),
                          draft, str(follow_up), source)).lastrowid
    print(f"Saved draft for lead {lead}.")
    print(f"Staff review: python dealership.py review {lead}")


def review(db, lead):
    row = db.execute("SELECT name,draft,status FROM leads WHERE id=?", (lead,)).fetchone()
    if not row:
        raise ValueError("Unknown lead.")
    print(row["name"], row["draft"], sep="\n")
    if row["status"] != "pending":
        print("Review already recorded:", row["status"])
        return
    decision = ask("Type approve or decline, or press Enter to leave pending")
    if decision in ("approve", "decline"):
        status = {"approve": "approved", "decline": "declined"}[decision]
        with db:
            updated = db.execute("UPDATE leads SET status=? WHERE id=? AND status='pending'",
                                 (status, lead)).rowcount
        print(status if updated else "Another reviewer already decided.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=ROOT / "local" / "leads.sqlite3")
    commands = parser.add_subparsers(dest="command", required=True)
    new = commands.add_parser("new")
    new.add_argument("--ai", action="store_true", help="Send enquiry text to Groq for extraction")
    chat_parser = commands.add_parser("chat")
    for command in (new, chat_parser):
        sources = command.add_mutually_exclusive_group()
        sources.add_argument("--inventory", type=Path)
        sources.add_argument("--sheet", action="store_true")
    commands.add_parser("index-pdfs").add_argument("folder", type=Path)
    commands.add_parser("policy").add_argument("question")
    finance = commands.add_parser("emi")
    for field in ("price", "down_payment", "annual_rate"):
        finance.add_argument(field, type=float)
    finance.add_argument("months", type=int)
    commands.add_parser("review").add_argument("id", type=int)
    commands.add_parser("sync-lead").add_argument("id", type=int)
    commands.add_parser("pipeline")
    commands.add_parser("due")
    commands.add_parser("done").add_argument("id", type=int)
    args = parser.parse_args()
    args.db.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(args.db)
    db.row_factory = sqlite3.Row
    try:
        if args.command == "chat":
            from advisor import chat
            return chat(args.inventory, args.sheet)
        if args.command == "emi":
            print(emi(args.price, args.down_payment, args.annual_rate, args.months))
            return
        if args.command in {"index-pdfs", "policy"}:
            from knowledge import index, evidence
            if args.command == "index-pdfs":
                print(index(args.folder))
            else:
                print("\n".join(evidence(args.question)) or "No relevant approved evidence found.")
            return
        db.execute("""CREATE TABLE IF NOT EXISTS leads (
            id INTEGER PRIMARY KEY, name TEXT, enquiry TEXT, needs TEXT, draft TEXT,
            source TEXT, due TEXT, status TEXT DEFAULT 'pending', completed TEXT)""")
        if args.command == "new":
            intake(db, args)
        elif args.command == "sync-lead":
            consent = ask("Has the buyer consented to sharing this lead with the dealer's Google Sheet? Type yes")
            print(sync_approved(db, args.id, consent.lower() == "yes"))
        elif args.command == "review":
            review(db, args.id)
        elif args.command == "done":
            with db:
                updated = db.execute("UPDATE leads SET completed=? WHERE id=? AND "
                                     "status='approved' AND completed IS NULL",
                                     (str(date.today()), args.id)).rowcount
            print("Follow-up completed." if updated else "No open approved follow-up for this ID.")
        else:
            query = "SELECT * FROM leads"
            params = ()
            if args.command == "due":
                query += " WHERE due<=? AND completed IS NULL AND status='approved'"
                params = (str(date.today()),)
            rows = db.execute(query + " ORDER BY due,id", params).fetchall()
            for row in rows:
                print(f"#{row['id']} {row['name']} | {row['status']} | follow-up "
                      f"{row['due']} | {row['completed'] or 'open'}")
            if not rows:
                print("No leads in this view.")
    except (ValueError, OSError, sqlite3.Error) as error:
        parser.exit(1, f"{error}\n")
    finally:
        db.close()


if __name__ == "__main__":
    main()

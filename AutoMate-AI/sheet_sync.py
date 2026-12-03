"""Approved rental exports shared by the Telegram bot and the owner portal."""
from contextlib import closing
import os
from pathlib import Path
import sqlite3

import gspread
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parent
HEADERS = ["Booking ID", "Renter alias", "Car ID", "Pickup", "Return", "Base INR"]


def settings():
    values = dotenv_values(ROOT / ".env")
    return tuple(os.getenv(k) or values.get(k) or "" for k in
                 ("AUTOMATE_SHEET_ID", "GOOGLE_APPLICATION_CREDENTIALS"))


def worksheet(config):
    book, key = config
    client = gspread.service_account(filename=str(ROOT / key))
    client.set_timeout(12)
    return client.open_by_key(book).worksheet("Rentals")


def ledger():
    folder = ROOT / "local"
    folder.mkdir(exist_ok=True)
    db = sqlite3.connect(folder / "sheet-exports.sqlite3", timeout=40)
    db.execute("CREATE TABLE IF NOT EXISTS exports(book TEXT, booking INTEGER, PRIMARY KEY(book, booking))")
    return db


def exported(book):
    with closing(ledger()) as db:
        return {row[0] for row in db.execute("SELECT booking FROM exports WHERE book=?", (book,))}


def write_sheet(row):
    config = settings()
    if not all(config):
        return False
    # Serialize bot and portal writers without locking the rental calendar.
    with closing(ledger()) as db, db:
        db.execute("BEGIN IMMEDIATE")
        tab = worksheet(config)
        ids = tab.col_values(1)
        key = f"RENT-{row['id']}"
        if key not in ids:
            values = [key, row["alias"], row["vehicle"], row["pickup"], row["dropoff"], row["total"]]
            tab.append_rows([values] if ids else [HEADERS, values], value_input_option="RAW")
        db.execute("INSERT OR IGNORE INTO exports VALUES (?,?)", (config[0], row["id"]))
    return True

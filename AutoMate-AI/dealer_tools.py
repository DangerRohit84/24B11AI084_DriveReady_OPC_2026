"""Read approved inventory and calculate illustrative loan payments."""
import json
import math
import os
from datetime import date, datetime, timezone
from uuid import uuid4

from dotenv import load_dotenv
from agent import ROOT, match_rows, shortlist


def worksheet(name):
    import gspread
    from google.auth.exceptions import GoogleAuthError
    from requests import RequestException

    load_dotenv(ROOT / ".env")
    key = os.getenv("AUTOMATE_SHEET_ID")
    credentials = os.getenv("GOOGLE_APPLICATION_CREDENTIALS")
    if not key or not credentials:
        raise ValueError("Configure AUTOMATE_SHEET_ID and GOOGLE_APPLICATION_CREDENTIALS.")
    try:
        return gspread.service_account(filename=credentials).open_by_key(key).worksheet(name)
    except (gspread.GSpreadException, GoogleAuthError, RequestException, PermissionError) as exc:
        raise ValueError(f"Cannot open the {name} worksheet. Check credentials and sharing.") from exc


def inventory(needs, path=None, sheet=False):
    if sheet:
        values = worksheet("Inventory").get_all_values()
        if not values:
            raise ValueError("The Inventory worksheet has no header.")
        headers, *records = values
        rows = [dict(zip(headers, record)) for record in records]
        return match_rows(rows, headers, needs, date.today()), "Google Sheets Inventory"
    if path:
        return shortlist(path, needs, date.today()), str(path)
    return shortlist(ROOT / "demo_inventory.csv", needs, date(2026, 11, 30)), "Fictional demo snapshot 2026-11-30"


def emi(price, down, annual_rate, months):
    if not all(math.isfinite(v) for v in (price, down, annual_rate)):
        raise ValueError("Enter finite amounts.")
    if not 0 <= down < price or not 0 <= annual_rate <= 60 or not 1 <= months <= 120:
        raise ValueError("Check price, down payment, annual rate (0-60%) and term (1-120 months).")
    principal = price - down
    rate = annual_rate / 1200
    payment = principal / months if rate == 0 else principal * rate / -math.expm1(-months * math.log1p(rate))
    return f"Estimated EMI: INR {payment:,.2f}/month for {months} months. Excludes fees; lender terms may vary."


def sync_approved(db, lead_id, consent):
    if not consent:
        raise ValueError("Buyer consent is required to copy the enquiry to Google Sheets.")
    row = db.execute("SELECT * FROM leads WHERE id=? AND status='approved'", (lead_id,)).fetchone()
    if row is None:
        raise ValueError("Choose a staff-approved lead.")
    # Keep a stable remote ID even if the network drops after Sheets accepts the row.
    with db:
        db.execute("CREATE TABLE IF NOT EXISTS sheet_ids (lead INTEGER PRIMARY KEY, remote TEXT UNIQUE)")
        db.execute("INSERT OR IGNORE INTO sheet_ids VALUES (?, ?)", (lead_id, str(uuid4())))
    remote = db.execute("SELECT remote FROM sheet_ids WHERE lead=?", (lead_id,)).fetchone()[0]
    needs = json.loads(row["needs"])
    fields = dict(lead_id=remote, created_at_utc=datetime.now(timezone.utc).isoformat(),
                  customer_name=row["name"], contact="", budget_max_inr=needs["budget_inr"],
                  preferred_vehicle=needs["body_type"], fuel_preference=needs["fuel_type"],
                  transmission_preference=needs["transmission"], location=needs["location"],
                  purchase_timeline=needs["timeline"], notes=row["enquiry"], consent_confirmed="TRUE")
    with db:
        db.execute("BEGIN IMMEDIATE")
        sheet = worksheet("Leads")
        headers = sheet.row_values(1)
        if set(headers) != set(fields) or len(headers) != len(fields):
            raise ValueError("The Leads worksheet must use the Day 4 lead headers.")
        if remote in sheet.col_values(headers.index("lead_id") + 1):
            return "Lead already present in Sheets."
        sheet.append_row([fields[key] for key in headers], value_input_option="RAW")
    return "Approved lead copied to Sheets."

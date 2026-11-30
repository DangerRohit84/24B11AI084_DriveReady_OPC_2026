"""Qualify enquiries and draft replies from a dealer's CSV records."""
import csv
import json
import os
from collections import Counter
from datetime import date, datetime, timedelta
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parent


class Needs(BaseModel):
    budget_inr: int | None = Field(default=None, gt=0)
    body_type: str = ""
    fuel_type: str = ""
    transmission: str = ""
    location: str = ""
    timeline: str = ""


def model_suggestion(enquiry):
    load_dotenv(ROOT / ".env")
    key = os.getenv("GROQ_API_KEY")
    if not key:
        raise ValueError("Set GROQ_API_KEY in AutoMate-AI/.env to enable model-assisted intake.")
    client = OpenAI(api_key=key, base_url="https://api.groq.com/openai/v1",
                    max_retries=1, timeout=20)
    result = client.chat.completions.create(
        model=os.getenv("AUTOMATE_MODEL", "openai/gpt-oss-120b"),
        temperature=0,
        response_format={"type": "json_object"},
        messages=[{"role": "system", "content": (
            "Extract the buyer's explicit requirements as JSON. Use integer budget_inr "
            "(one lakh = 100000), body_type, fuel_type, transmission, location and timeline. "
            "Use null for unknown budget and empty strings for unknown text. No guesses.")},
            {"role": "user", "content": enquiry}])
    return Needs.model_validate_json(result.choices[0].message.content)


def shortlist(path, needs, today):
    with path.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source)
        return match_rows(list(reader), reader.fieldnames, needs, today)


def match_rows(rows, headers, needs, today):
    required = {"vehicle_id", "make", "model", "asking_price_inr", "status",
                "last_verified_at", "fuel_type", "transmission", "location"}
    if not required.issubset(headers or []):
        raise ValueError("Inventory is missing required columns.")
    ids = Counter((row.get("vehicle_id") or "").strip().casefold() for row in rows)
    matches = []
    for row in rows:
        try:
            price = int(row["asking_price_inr"])
            checked = datetime.fromisoformat(row["last_verified_at"].replace("Z", "+00:00")).date()
        except (ValueError, TypeError, KeyError, AttributeError):
            continue
        if not all(row.get(field) and row[field].strip() for field in required):
            continue
        if ids[row["vehicle_id"].strip().casefold()] != 1 or row["status"].strip().lower() != "available":
            continue
        if not today - timedelta(days=7) <= checked <= today:
            continue
        if not 0 < price <= needs.budget_inr:
            continue
        if any(getattr(needs, field).casefold() not in ("", (row.get(field) or "").strip().casefold())
               for field in ("body_type", "fuel_type", "transmission", "location")):
            continue
        matches.append((price, row))
    return [row for _, row in sorted(matches, key=lambda pair: (pair[0], pair[1]["vehicle_id"]))[:3]]


def draft_reply(matches):
    if not matches:
        return "I could not find a recently verified match. May we discuss other preferences?"
    lines = ["These listings match your preferences:"]
    for row in matches:
        lines.append("{make} {model}, INR {asking_price_inr} ({location}, ref {vehicle_id}, "
                     "verified {last_verified_at}).".format(**row))
    return "\n".join(lines + ["Our team can recheck availability and arrange the next step."])


def encode_needs(needs):
    return json.dumps(needs.model_dump(), ensure_ascii=False)

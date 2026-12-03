"""Read-only fleet advice using the current trip quote and optional Groq model."""
import json
import os
from pathlib import Path

import requests
from dotenv import dotenv_values

from rentals import CATALOG, quotes


def answer(db, args):
    question = args.get("question", "").strip()
    if not 1 <= len(question) <= 1200:
        raise ValueError("Ask a rental question of up to 1200 characters.")
    lookup = question.casefold().replace("\u2011", "-").replace("\u2013", "-")
    car = next((c for c in CATALOG if c["id"].casefold() in lookup or c["model"].casefold() in lookup), None)
    if car is None:
        car = next((c for c in CATALOG if c["id"] == args.get("vehicle")), None)
    if car and any(word in lookup for word in ("fuel", "petrol", "diesel", "cng", "electric", "hybrid")) and not any(
            word in lookup for word in ("cost", "pay", "included", "mileage", "efficiency", "consumption", "tank", "capacity", "deposit", "charge", "compare")):
        return f"{car['brand']} {car['model']} ({car['id']}) uses {car['fuel'].lower()} in our demo fleet."
    try:
        totals = {r["id"]: r["total"] for r in quotes(db, "Vizag", args["pickup"], args["dropoff"])}
    except (ValueError, KeyError):
        totals = None
    config = dotenv_values(Path(__file__).with_name(".env"))
    key = os.getenv("GROQ_API_KEY") or config.get("GROQ_API_KEY")
    if not key:
        words = question.casefold().split()
        matches = [c for c in CATALOG if any(w in (c["brand"]+" "+c["model"]+" "+c["gear"]+" "+c["body"]).casefold().split() for w in words) and (totals is None or c["id"] in totals)]
        if matches:
            return "\n".join(f"{c['brand']} {c['model']} - INR {c['rate']}/day" for c in matches[:8])
        return "I can check the calendar and compare cars. Choose a model, brand or transmission to narrow your search."
    context = [{"model": c["brand"]+" "+c["model"], "id":c["id"], "gear":c["gear"], "fuel":c["fuel"], "body":c["body"],
                "daily_INR":c["rate"], "trip_INR":totals.get(c["id"]) if totals is not None else None} for c in CATALOG]
    try:
        response = requests.post("https://api.groq.com/openai/v1/chat/completions",
            headers={"Authorization":"Bearer "+key}, timeout=18,
            json={"model":os.getenv("AUTOMATE_MODEL") or config.get("AUTOMATE_MODEL") or "openai/gpt-oss-120b",
                  "messages":[{"role":"system","content":"You advise renters in Vizag. Use only the supplied demo catalog. Trip INR is null when no valid quote exists. Inspection details are pending. Deposit INR 2000, 120 km/day included and INR 10/km extra. Owner approval required. You cannot submit, approve or change bookings. Offer concise choices and direct renters to View car to request. Never claim a booking was made."},
                              {"role":"user","content":json.dumps({"question":question,"selected":args.get("vehicle"),"fleet":context})}]})
        response.raise_for_status()
        reply = response.json()["choices"][0]["message"]["content"]
        if not isinstance(reply, str) or not reply.strip():
            raise ValueError("Empty answer")
        return reply
    except (requests.RequestException, ValueError, IndexError, KeyError, TypeError):
        return "AI advice is temporarily unavailable. Use Check availability or View car to continue booking."

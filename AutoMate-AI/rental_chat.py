"""Read-only fleet advice using the current trip quote and optional Groq model."""
import json
import os
import re
from pathlib import Path

import requests
from dotenv import dotenv_values

from rentals import CATALOG, quotes, window


RULES = json.loads((Path(__file__).parent / "site/dist/assistant-rules.json").read_text("utf8"))


def named_cars(question):
    text = re.sub(r"[\u2010-\u2015\u2212]", "-", question.casefold())
    return [c for c in CATALOG if c["id"].casefold() in text or
            re.search(r"\b" + re.escape(c["model"].casefold()) + r"\b", text)]


def answer(db, args):
    question = args.get("question", "").strip()
    if not 1 <= len(question) <= 1200:
        raise ValueError("Ask a rental question of up to 1200 characters.")
    named = named_cars(question)
    car = named[0] if len(named) == 1 else next((c for c in CATALOG if c["id"] == args.get("vehicle")), None)
    if car and len(named) <= 1:
        simple = question.casefold().replace(car["model"].casefold(),"").replace(car["brand"].casefold(),"")
        simple = re.sub(r"viz[\W_]*\d+", "", simple)
        if re.fullmatch(r"[\s?.,]*(?:(?:what|which|the|is|a|does|it|this|car|of|type|use|uses|run|on|fuel|petrol|diesel|or)[\s?.,]*)+", simple) and re.search(r"fuel|petrol|diesel", simple):
            return f"{car['brand']} {car['model']} ({car['id']}) uses {car['fuel'].lower()} in our demo fleet."
    try:
        totals = {r["id"]: r["total"] for r in quotes(db, "Vizag", args["pickup"], args["dropoff"])}
    except (ValueError, KeyError):
        totals = None
    if re.search(r"another|second|two cars|multiple cars", question, re.I) and re.search(r"book|request|pending|return|approv", question, re.I) and not re.search(r"price|cost|fuel|deposit", question, re.I):
        return RULES["bookings"]
    # Calculate prices before composing the reply, including when the model is offline.
    breakdown = []
    if car and totals is not None:
        _, _, days = window(args["pickup"], args["dropoff"])
        base, included = car["rate"] * days, 120 * days
        if car["id"] not in totals:
            breakdown.append("This car is unavailable for the selected dates. The price below is hypothetical, not a bookable quote.")
        breakdown.append(f"For the selected {days}-day trip: INR {base} base hire, INR 2000 refundable deposit, INR {base+2000} at pickup. {included} km included.")
        distance = re.search(r"\b(\d{1,6})\s*(?:km|kilomet(?:er|re)s?)\b", question, re.I)
        if distance:
            km = int(distance[1])
            extra = max(0, km-included)
            breakdown.append(f"For {km} km: {extra} excess km x INR 10 = INR {extra*10}. Estimated hire including excess: INR {base+extra*10}. Fuel and tolls are separate.")
    config = dotenv_values(Path(__file__).with_name(".env"))
    key = os.getenv("GROQ_API_KEY") or config.get("GROQ_API_KEY")
    def offline():
        matches = named or ([car] if car else [])
        facts = [f"{c['brand']} {c['model']} ({c['id']}): {c['gear']}, {c['fuel']}, INR {c['rate']}/day."
                 for c in matches]
        if re.search(r"price|cost|base hire|excess|deposit|trip total", question, re.I):
            facts.extend(breakdown)
        for rule in RULES["offline"]:
            if re.search(rule["pattern"], question, re.I):
                facts.append(rule["answer"])
        if re.search(r"availab|quote|trip price", question, re.I):
            if totals is None:
                facts.append("Choose future pickup and return dates in IST to check the calendar.")
            else:
                scope = [c["id"] for c in matches] if matches else list(totals)
                facts.extend(f"{v}: INR {totals[v]} base hire for the selected dates." if v in totals
                             else f"{v} is unavailable for the selected dates." for v in scope)
        if not facts:
            facts.append(RULES["telegram" if args.get("channel")=="telegram" else "website"])
        return "\n".join(facts)

    if not key:
        return offline()
    context = [{"model": c["brand"]+" "+c["model"], "id":c["id"], "gear":c["gear"], "fuel":c["fuel"], "body":c["body"],
                "daily_INR":c["rate"], "available":c["id"] in totals if totals is not None else None, "trip_INR":totals.get(c["id"]) if totals is not None else None} for c in CATALOG]
    try:
        response = requests.post("https://api.groq.com/openai/v1/chat/completions",
            headers={"Authorization":"Bearer "+key}, timeout=18,
            json={"model":os.getenv("AUTOMATE_MODEL") or config.get("AUTOMATE_MODEL") or "openai/gpt-oss-120b",
                  "messages":[{"role":"system","content":"\n".join(RULES[k] for k in
                        ("instructions","terms","bookings","calendar", "telegram" if args.get("channel")=="telegram" else "website"))},
                              {"role":"user","content":json.dumps({"question":question, "prior_exchange":args.get("context","")[:850],
                               "selected":car["id"] if car else None, "calculated_quote":breakdown, "quote_window_IST":[args["pickup"],args["dropoff"]] if totals is not None else None,
                               "fleet":context})}]})
        response.raise_for_status()
        reply = response.json()["choices"][0]["message"]["content"]
        if not isinstance(reply, str) or not reply.strip():
            raise ValueError("Empty answer")
        return reply
    except (requests.RequestException, ValueError, IndexError, KeyError, TypeError):
        return offline()

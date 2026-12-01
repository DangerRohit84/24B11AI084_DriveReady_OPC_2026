import re

from tools import Rental, RATES


def interpret(message, model=None):
    text = message.strip()
    if text.lower().startswith("owner "):
        return {"intent": "marketing"}
    if text.lower().startswith("rent,"):
        try:
            _, name, car, pickup, days = [part.strip() for part in text.split(",")]
            order = Rental(name=name, car=car.lower(), pickup=pickup, days=days)
            return {"intent": "booking", "order": order.model_dump(mode="json")}
        except ValueError:
            return {"intent": "incomplete"}
    if model is not None:
        parsed = model.invoke([
            ("system", "Classify a rental enquiry as booking, price, faq or incomplete. "
             "For booking extract only explicit alias, car, ISO pickup date and positive days. "
             "Missing or ambiguous fields mean incomplete. Never invent a date or name."),
            ("human", text)])
        if parsed.intent == "booking" and parsed.order is None:
            return {"intent": "incomplete"}
        return {"intent": parsed.intent, "order": parsed.order.model_dump(mode="json") if parsed.order else None}
    if re.search(r"\b(price|rate|rates|cost)\b", text, re.I):
        return {"intent": "price"}
    if re.search(r"\b(deposit|kilometres|fuel|hours|open)\b", text, re.I):
        return {"intent": "faq"}
    return {"intent": "incomplete"}


def support(intent):
    if intent == "price":
        return "Demo daily rates: " + ", ".join(f"{car} INR {rate}" for car, rate in RATES.items())
    if intent == "faq":
        return ("Demo terms: 120 km per started day, INR 10 per extra km, INR 2000 refundable "
                "deposit. Renter pays fuel. Confirm opening hours with the operator.")
    return "Please enter rent, renter alias, car, YYYY-MM-DD, number of days."


def marketing(message):
    brief = message.strip()[6:].strip()
    return f"Draft for owner review: Planning a trip to Vizag? Ask us about {brief}. Dates and terms subject to confirmation."

"""Route staff enquiries through the rental calendar and owner review."""
import logging
from pathlib import Path
from typing import TypedDict

from langgraph.graph import END, START, StateGraph
from rentals import decide


class State(TypedDict, total=False):
    message: str
    route: str
    number: int
    draft: str
    reply: str


def invoice(db, number):
    row = db.execute("SELECT * FROM requests WHERE id=? AND status='approved'", (number,)).fetchone()
    if row is None:
        raise ValueError("An approved booking ID is required for an invoice.")
    return (f"Demo invoice #{number}: {row['alias']} | {row['vehicle']} | "
            f"{row['pickup']} to {row['dropoff']} IST | base hire INR {row['total']}")


def build(db, intake, ai, log):
    def supervisor(s):
        verb = s["message"].split(maxsplit=1)[0].lower()
        route = {"rent": "sales", "promo": "marketing", "review": "review",
                 "invoice": "operations"}.get(verb, "support")
        log.info("route=%s", route)
        return {"route": route}

    def sales(s):
        number = intake(db, ai, s["message"])
        if number is None:
            return {"reply": "Enquiry closed."}
        return {"number": number}

    def marketing(s):
        _, _, brief = s["message"].partition(" ")
        if not brief.strip():
            return {"reply": "Enter promo followed by the offer to draft."}
        return {"draft": f"Planning a trip to Vizag? Ask us about {brief.strip()}. Subject to availability."}

    def review(s):
        if s.get("draft"):
            print(s["draft"])
            approved = input("Approve this local draft? (yes/no): ").strip().lower() == "yes"
            log.info("marketing approved=%s", approved)
            return {"reply": "Approved draft: " + s["draft"] if approved else "Draft declined."}
        number = s.get("number") or int(s["message"].partition(" ")[2])
        row = db.execute("SELECT * FROM requests WHERE id=? AND status='pending'", (number,)).fetchone()
        if row is None:
            raise ValueError("Choose a pending booking.")
        print(f"Review #{number}: {row['alias']} | {row['vehicle']} | {row['pickup']} to "
              f"{row['dropoff']} IST | INR {row['total']} base")
        answer = input("Owner: approve, decline, or Enter to leave pending: ").strip().lower()
        if answer not in ("approve", "decline"):
            return {"reply": "Request remains pending."}
        status = decide(db, number, answer == "approve")
        log.info("booking=%s decision=%s", number, status)
        return {"number": number} if status == "approved" else {"reply": "Request declined."}

    def operations(s):
        number = s.get("number") or int(s["message"].partition(" ")[2])
        log.info("invoice lookup booking=%s", number)
        return {"reply": invoice(db, number)}

    def support(s):
        rates = db.execute("SELECT model,daily FROM fleet ORDER BY daily,id")
        return {"reply": "Daily rates: " + ", ".join(f"{r[0]} INR {r[1]}" for r in rates)
                + ". Demo terms: 120 km/day included, INR 10/extra km, INR 2000 refundable deposit."
                + " Fuel and tolls are paid by the renter."}

    graph = StateGraph(State)
    for name, handler in (("supervisor", supervisor), ("sales", sales), ("review", review),
                          ("operations", operations), ("support", support), ("marketing", marketing)):
        graph.add_node(name, handler)
    graph.add_edge(START, "supervisor")
    graph.add_conditional_edges("supervisor", lambda s: s["route"])
    for name in ("sales", "marketing"):
        graph.add_conditional_edges(name, lambda s: END if s.get("reply") else "review")
    graph.add_conditional_edges("review", lambda s: END if s.get("reply") else "operations")
    graph.add_edge("operations", END)
    graph.add_edge("support", END)
    return graph.compile()


def run(db, intake, ai):
    import sqlite3
    directory = Path(__file__).resolve().parent / "local"
    directory.mkdir(exist_ok=True)
    log = logging.getLogger("automate.rental.team")
    log.setLevel(logging.INFO)
    handler = logging.FileHandler(directory / "team.log", encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(message)s"))
    log.addHandler(handler)
    try:
        graph = build(db, intake, ai, log)
        print("Staff commands: rates | rent [trip details] | promo OFFER | review ID | invoice ID | quit")
        while True:
            message = input("Team: ").strip()
            if message.lower() == "quit":
                return
            if message:
                try:
                    print(graph.invoke({"message": message})["reply"])
                except (ValueError, sqlite3.Error) as error:
                    log.warning("request failed: %s", type(error).__name__)
                    print(error)
    finally:
        log.removeHandler(handler)
        handler.close()

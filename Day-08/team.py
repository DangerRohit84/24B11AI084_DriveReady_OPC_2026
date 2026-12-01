from typing import TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from agents import interpret, marketing, support
from tools import Rental, RATES, log, save_invoice


class State(TypedDict, total=False):
    message: str
    number: str
    intent: str
    order: dict
    post: str
    approved: bool
    reply: str
    next: str


def build(directory, model=None):
    def supervisor(s):
        if "intent" not in s:
            parsed = interpret(s["message"], model)
            node = "marketing" if parsed["intent"] == "marketing" else "sales"
            update = parsed
        else:
            update = {}
            if s.get("reply"):
                node = END
            elif "approved" not in s:
                node = "review"
            else:
                node = "operations" if s["approved"] else "decline"
        log.info("request=%s next=%s", s["number"], node)
        return {**update, "next": node}

    def sales(s):
        if s["intent"] == "booking":
            return {"order": s["order"]}
        return {"reply": support(s["intent"])}

    def review(s):
        if s.get("post"):
            summary = s["post"]
        else:
            order = Rental(**s["order"])
            summary = f"{order.name}: {order.car} from {order.pickup}, {order.days} days, INR {RATES[order.car]*order.days}"
        return {"approved": interrupt(summary) is True}

    def operations(s):
        if s.get("post"):
            return {"reply": "Approved local draft: " + s["post"]}
        return {"reply": save_invoice(directory, s["number"], Rental(**s["order"]))}

    graph = StateGraph(State)
    graph.add_node("supervisor", supervisor)
    specialists = {"sales": sales, "marketing": lambda s: {"post": marketing(s["message"])},
                   "review": review, "operations": operations,
                   "decline": lambda s: {"reply": "Declined by owner."}}
    graph.add_edge(START, "supervisor")
    for name, handler in specialists.items():
        graph.add_node(name, handler)
        graph.add_edge(name, "supervisor")
    graph.add_conditional_edges("supervisor", lambda s: s["next"])
    return graph.compile(checkpointer=InMemorySaver())

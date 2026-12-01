from typing import TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from tools import parse_request, save_request


class State(TypedDict, total=False):
    message: str
    request: dict
    approved: bool
    reply: str


def sales(state):
    try:
        return {"request": parse_request(state["message"])}
    except ValueError:
        return {"reply": "Enter name, car model, positive rental days, YYYY-MM-DD."}


def review(state):
    request = state["request"]
    decision = interrupt("{name}: {car} for {days} day(s) starting {date}, INR {total}".format(**request))
    return {"approved": decision is True}


def operations(state):
    save_request(state["request"])
    return {"reply": "Owner-approved rental request saved."}


builder = StateGraph(State)
builder.add_node("sales", sales)
builder.add_node("review", review)
builder.add_node("operations", operations)
builder.add_node("decline", lambda state: {"reply": "Rental request declined."})
builder.add_edge(START, "sales")
builder.add_conditional_edges("sales", lambda state: "review" if state.get("request") else END)
builder.add_conditional_edges("review", lambda state: "operations" if state["approved"] else "decline")
builder.add_edge("operations", END)
builder.add_edge("decline", END)
graph = builder.compile(checkpointer=InMemorySaver())

import argparse
import logging
import os
from typing import Literal
from uuid import uuid4

from langgraph.types import Command
from pydantic import BaseModel

from team import build
from tools import DATA, ROOT, Rental, log


class Intake(BaseModel):
    intent: Literal["booking", "price", "faq", "incomplete"]
    order: Rental | None = None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--ai", action="store_true", help="Enable Groq free-form intake")
    args = parser.parse_args()
    model = None
    if args.ai:
        from dotenv import load_dotenv
        from langchain_groq import ChatGroq
        load_dotenv(ROOT / ".env")
        if not os.getenv("GROQ_API_KEY"):
            parser.error("Set your own GROQ_API_KEY in Day-08/.env to use --ai.")
        model = ChatGroq(model=os.getenv("AUTOMATE_MODEL", "openai/gpt-oss-120b"),
                         temperature=0, timeout=20, max_retries=1).with_structured_output(Intake)
    DATA.mkdir(exist_ok=True)
    logging.basicConfig(filename=DATA / "team.log", level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s")
    graph = build(DATA / "records", model)
    print("Try rates, rent, Ravi, swift, 2026-12-18, 2 or owner weekend rentals. Type quit to exit.")
    while True:
        msg = input("Message: ").strip()
        if msg.lower() == "quit":
            return
        number = str(uuid4())
        config = {"configurable": {"thread_id": number}}
        try:
            result = graph.invoke({"message": msg, "number": number}, config)
            if result.get("__interrupt__"):
                print(result["__interrupt__"][0].value)
                yes = input("Owner approval (yes/no): ").strip().lower() == "yes"
                result = graph.invoke(Command(resume=yes), config)
            print(result["reply"])
        except Exception as error:
            log.error("request=%s error=%s", number, type(error).__name__)
            print("Request could not finish. Check the last route in local/team.log.")


if __name__ == "__main__":
    main()

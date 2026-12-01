"""Optional structured trip intake. Staff confirm each value before quoting."""
import os
from datetime import datetime
from dotenv import load_dotenv
from openai import OpenAI, OpenAIError
from pydantic import BaseModel
from agent import ROOT
from rentals import IST


class Trip(BaseModel):
    city: str | None = None
    pickup: str | None = None
    dropoff: str | None = None
    body: str | None = None
    gearbox: str | None = None
    budget: int | None = None


def extract(message):
    load_dotenv(ROOT / ".env")
    if not os.getenv("GROQ_API_KEY"):
        print("Groq key unavailable. Enter trip details below.")
        return {}
    client = OpenAI(api_key=os.environ["GROQ_API_KEY"], base_url="https://api.groq.com/openai/v1",
                    timeout=20, max_retries=1)
    try:
        result = client.chat.completions.create(model=os.getenv("AUTOMATE_MODEL", "openai/gpt-oss-120b"),
            temperature=0, response_format={"type": "json_object"}, messages=[
                {"role": "system", "content": "Extract a rental enquiry as JSON with city, pickup, dropoff, "
                 "body, gearbox, budget (maximum whole INR for entire trip). Unknowns are null. "
                 "Use YYYY-MM-DD HH:MM local times. Leave ambiguous times null. Current IST time: "
                 + datetime.now(IST).isoformat(timespec="minutes")},
                {"role": "user", "content": message}])
        return Trip.model_validate_json(result.choices[0].message.content).model_dump()
    except (OpenAIError, IndexError, ValueError, TypeError):
        print("Could not extract trip details. Enter them below.")
        return {}

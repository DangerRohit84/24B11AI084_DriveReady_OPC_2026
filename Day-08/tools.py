from datetime import date
from pathlib import Path
import logging

from pydantic import BaseModel, Field
from typing import Literal

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "local"
RATES = {"swift": 2100, "grand i10": 2350, "ertiga": 3200}
log = logging.getLogger("rental.team")


class Rental(BaseModel):
    name: str = Field(min_length=1)
    car: Literal["swift", "grand i10", "ertiga"]
    pickup: date
    days: int = Field(gt=0)


def save_invoice(directory, number, rental):
    import chromadb
    invoice = (f"Demo invoice {number}: {rental.name}, {rental.car}, pickup {rental.pickup}, "
               f"{rental.days} day(s) x INR {RATES[rental.car]} = INR {rental.days * RATES[rental.car]}.")
    records = chromadb.PersistentClient(path=str(directory)).get_or_create_collection(
        "rental_invoices", embedding_function=None)
    # Invoices are retrieved by request ID. No semantic search or model download is needed.
    records.upsert(ids=[number], documents=[invoice], embeddings=[[1.0]],
                   metadatas=[{"car": rental.car, "days": rental.days}])
    return invoice

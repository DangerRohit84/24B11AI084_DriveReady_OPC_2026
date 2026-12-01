import csv
from datetime import date
from pathlib import Path

DAILY_RATES = {"swift": 2100, "grand i10": 2350, "ertiga": 3200}
REQUESTS = Path(__file__).parent / "data" / "approved_requests.csv"


def parse_request(message):
    name, car, days, day = (part.strip() for part in message.split(","))
    car = car.lower()
    days = int(days)
    if not name or car not in DAILY_RATES or days < 1:
        raise ValueError("Check customer, car model and days.")
    return dict(name=name, car=car, days=days,
                date=date.fromisoformat(day).isoformat(), total=days * DAILY_RATES[car])


def save_request(request):
    REQUESTS.parent.mkdir(exist_ok=True)
    with REQUESTS.open("a+", newline="", encoding="utf-8") as output:
        writer = csv.DictWriter(output, fieldnames=list(request))
        if output.tell() == 0:
            writer.writeheader()
        writer.writerow(request)

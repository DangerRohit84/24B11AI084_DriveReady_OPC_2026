# AutoMate AI self-drive rental assistant

The rental operator console turns a trip enquiry into a fleet shortlist, a rupee quote and an owner-reviewed booking. The demo uses three fictional cars in Vizag. All times are local IST. The SQLite calendar persists between sessions.

## Try a booking

From the repository root on Windows:

```powershell
.\.venv\Scripts\python.exe AutoMate-AI\app.py new
```

Enter Vizag, a future Friday at 18:00 and the following Sunday at 18:00 (format YYYY-MM-DD HH:MM), hatchback, automatic and a total budget of 5000. In an empty calendar the Swift costs INR 4200 and the Grand i10 costs INR 4700. Quotes use the daily rate for each started 24-hour period. Choose a car ID and enter a fictional renter alias to create a pending request.

```powershell
.\.venv\Scripts\python.exe AutoMate-AI\app.py bookings
.\.venv\Scripts\python.exe AutoMate-AI\app.py approve 1
```

Use the actual request ID shown. To decline, use `decline ID`. Try requesting the same trip again after approval. The booked car drops out of the shortlist. Pending requests can compete for a car. Approval locks the database, rechecks the interval and records the decision atomically. A trip can begin exactly when the previous trip ends.

## Natural-language enquiry

Install the dependencies in requirements.txt and set GROQ_API_KEY in AutoMate-AI/.env. Run `app.py new --ai` with the project interpreter. Only the enquiry text is sent to Groq. Staff confirm extracted dates, preferences and budget before the local fleet calendar calculates the price. Manual intake runs with Python's standard library.

This first version assumes pickup and return at the same city, a flat daily rate, and zero turnaround time. Live fleet onboarding, payments and customer delivery are outside this demo. The [earlier dealership prototype](DEALERSHIP.md) is available through dealership.py.

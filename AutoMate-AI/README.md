# AutoMate AI self-drive rental assistant

The website in `site/dist` offers model photographs, rental terms, condition
disclosures, a guided assistant and trip date pickers. Run `python web.py` from this folder and open
`http://127.0.0.1:8765`. Choose dates, check availability, open a car, enter a
name and mobile number and select **Request this car**. **My bookings** in the same browser shows
the owner's decision. Clearing browser cookies removes access to that history.
The website, Telegram bot and operator console share the same SQLite calendar.
The browser assistant checks the trip calendar and supports optional Groq advice for open-ended rental questions. Model photos
are references. Replace them with actual fleet photos and inspection records
before offering a real vehicle. In Telegram, renters can also pick dates and
times using buttons and share their own mobile number with the owner.

The rental operator console turns a trip enquiry into a fleet shortlist, a rupee quote and an owner-reviewed booking. The demo uses 30 demo cars across 9 brands in Vizag. All times are local IST. The SQLite calendar persists between sessions.

## Try a booking

### Day 9 Telegram interface

Send /start, tap **Browse cars**, and choose a model at its listed daily rate.
Enter pickup and return times to check availability and see the base hire.
Enter a renter alias and share or type a mobile number for pickup, then tap **Submit request**. **My bookings** shows the
latest ten requests and their approval status for the current chat.

Run `python bot.py` from this folder to open the private-chat rental desk.
It uses the same local booking calendar as the operator console. Use /rates,
/quote and /rent as a customer. The configured owner receives Telegram requests, can list pending requests from both channels with /pending, and
can use /approve, /decline and /promo. Approval records base hire in Google
Sheets and emails a demo invoice to the owner. See the [Day 9 setup and
offline walkthrough](../Day-09/README.md).

For the Day 8 supervisor workflow, run
`.\.venv\Scripts\python.exe AutoMate-AI\app.py team` from the repository root.
Enter `rates` for support, `rent` for guided booking or `promo weekend rentals`
for a marketing draft. Staff review the quote before confirming. Approval checks
the existing SQLite calendar and generates a base-hire invoice. Use `review ID`
to resume a pending request and `invoice ID` to reprint an approved booking.
Add `--ai` after `team` to prefill trip fields from a free-form rent command.
Route decisions are logged in the project's ignored local directory.

To see a complete example with no typing, run this from the repository root:

```powershell
.\.venv\Scripts\python.exe AutoMate-AI\app.py demo
```

The walkthrough uses a fresh in-memory calendar each time. It quotes two cars for
a weekend, approves the Swift, then shows the second renter the remaining car.
The fictional plan includes 120 km per started day, INR 10 per additional km and
a refundable INR 2000 deposit. A 300 km weekend in the Swift gives INR 4200
base hire plus INR 600 estimated distance charges. Fuel and tolls are separate.
The pickup amount is base hire plus the deposit. Distance overage is estimated
for return. Saved requests record the base hire.

### Why show a price breakdown?

A Vizag operator publishes both a daily rate and a kilometre allowance. Revv
describes plan-dependent excess-distance charges, and Zoomcar asks guests to
review fuel, deposit and other booking terms. The demo uses its own illustrative
figures. [Ever Green Travels](https://www.evergreentravels.in/car-rental-vizag) ·
[Revv fee policy](https://www.revv.co.in/policy?page=policy&source=app&tab=terms) ·
[Zoomcar booking guide](https://www.zoomcar.com/blogs/guest/how-to-rent-a-self-drive-car-in-india/)

The first business question to test is whether an operator can give an accurate
quote faster. Compare a recent anonymised enquiry using the operator’s calendar
and approved terms. Record time to quote, missed charges, and any availability
disagreement before deciding whether a pilot is worthwhile.

### Enter a request yourself

From the repository root on Windows:

```powershell
.\.venv\Scripts\python.exe AutoMate-AI\app.py new
```

Enter Vizag, a future Friday at 18:00 and the following Sunday at 18:00 (format YYYY-MM-DD HH:MM), hatchback, automatic and a total budget of 5000. In an empty calendar the Swift costs INR 4200 and the Grand i10 costs INR 4700. Quotes use the daily rate for each started 24-hour period. Choose a car ID and enter a fictional renter alias to create a pending request.

```powershell
.\.venv\Scripts\python.exe AutoMate-AI\app.py bookings
.\.venv\Scripts\python.exe AutoMate-AI\app.py approve 1
```

Use the actual request ID shown. To decline, use `decline ID`. Try requesting the same trip again after approval. The booked car drops out of the shortlist. Pending requests immediately reserve the car for overlapping dates until cancelled or declined. Approval locks the database, rechecks the interval and records the decision atomically. A trip can begin exactly when the previous trip ends.

## Natural-language enquiry

Install the dependencies in requirements.txt and set GROQ_API_KEY in AutoMate-AI/.env. Run `app.py new --ai` with the project interpreter. Only the enquiry text is sent to Groq. Staff confirm extracted dates, preferences and budget before the local fleet calendar calculates the price. Manual intake runs with Python's standard library.

This first version assumes pickup and return at the same city, a flat daily rate, and zero turnaround time. Live fleet onboarding, payments and customer delivery are outside this demo. The [earlier dealership prototype](DEALERSHIP.md) is available through dealership.py.

## Owner portal and Google Sheets

Run `python AutoMate-AI/admin.py` from the repository root. Open
`http://127.0.0.1:8766/` and paste the owner key from
`AutoMate-AI/local/admin-key.txt`. The portal uses the website and bot calendar.
Filter pending requests, inspect renter contact and dates, and confirm an
approval or decline. Renters see the decision in My bookings. Approved requests
export to the Rentals tab. SQLite controls availability and decisions. Pending
and declined requests stay in the portal. The sheet receives the booking ID,
alias, car ID, pickup, return and base hire. Mobile numbers stay local.

To connect your own workbook, enable Google Sheets API and Google Drive API in
your Cloud project. Create a service account, download its JSON key into
`AutoMate-AI/local/google-sheets.json`, share the workbook with its
`client_email` as Editor, and name a worksheet `Rentals`. Put these two
settings in `AutoMate-AI/.env` alongside the Telegram settings.

```dotenv
GOOGLE_APPLICATION_CREDENTIALS=local/google-sheets.json
AUTOMATE_SHEET_ID=replace_with_the_ID_between_d_and_edit_in_your_workbook_URL
```

Save the file and select **Check connection** in the portal. Approvals attempt
sync immediately. Under **Awaiting Sheets sync**, use **Sync to Sheets** to
export earlier approvals or retry after an outage. The sync checks the booking
ID in column A before appending. The first export adds headers to an empty tab.
[Google's credential setup](https://developers.google.com/workspace/guides/create-credentials)

### Enable AI advice

Create a key in [Groq Console](https://console.groq.com/keys). Save
`GROQ_API_KEY=your_key_here` in AutoMate-AI/.env. The website reads it for
open-ended questions and Telegram supports `/ask QUESTION`. Try
“Which Toyota would suit a family trip?” Prices and availability come from
the local demo catalog and calendar. With AI enabled, the service sends the
question, selected vehicle ID and fleet quote data to Groq. Renter contact
records stay in the booking database.

The fleet browser and Telegram browse list show the highest daily rates first.
A renter can have one pending or approved booking at a time. The system checks
the normalized mobile number plus the browser session or Telegram chat. In
My bookings, select **Return car** after returning the vehicle. This releases
the reservation immediately. Owners can also record a return in the portal.

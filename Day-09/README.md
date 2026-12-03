# Day 9 Telegram rental desk

The December 2 class connected Telegram, Google Sheets and Gmail directly to a
bakery bot. This rental adaptation uses those three interfaces and the
standalone project's fleet calendar. Run the independent, offline exercise
from the repository root with `.\.venv\Scripts\python.exe Day-09\task.py`.
It simulates two renters and an owner. External deliveries are captured locally.

## Live setup

The local website submits requests directly to the shared calendar. Telegram
offers day and hour buttons, a next-week option, and a contact-sharing
button. The bot verifies the Telegram contact belongs to the sender.

For Google Sheets, enable Google Sheets API and Google Drive API in the same
Google Cloud project as your service account. Download its JSON key into a
private directory. Share your workbook with the JSON's client_email as Editor.
Create a tab named exactly Rentals with the headers below in row 1.

```text
Booking ID | Renter alias | Car ID | Pickup IST | Return IST | Base hire INR
```

In AutoMate-AI/.env set AUTOMATE_SHEET_ID to the part of the workbook URL
between /d/ and /edit, and GOOGLE_APPLICATION_CREDENTIALS to the absolute
JSON file path. Restart the bot after editing. An owner-approved demo request
should produce one row beginning RENT-. If delivery fails, fix the access or
tab name and repeat the same approval. [Service account setup](https://docs.gspread.org/en/latest/oauth2.html)

The offline exercise covers the renter buttons: Browse cars, select a vehicle,
enter dates, review the price, submit a request and check My bookings.

1. Use Telegram's official @BotFather and /newbot. Put TELEGRAM_BOT_TOKEN in
   AutoMate-AI/.env. Start with OWNER_CHAT_ID=0, send /myid in a private chat,
   replace 0 with your numeric ID and restart the bot.
2. Enable Google Sheets and Drive APIs for your Google Cloud project. Share a
   workbook with the service account as Editor. Create a Rentals tab with
   columns booking ID, renter alias, car ID, pickup, return and base INR.
   Set GOOGLE_APPLICATION_CREDENTIALS to the private JSON's absolute path and
   AUTOMATE_SHEET_ID to the workbook ID.
3. Configure GMAIL_ADDRESS, GMAIL_APP_PASSWORD and OWNER_EMAIL. Use the sending
   account's app password with two-step verification. Keep credentials private.
4. Install AutoMate-AI/requirements.txt with the project interpreter and run
   `.\.venv\Scripts\python.exe AutoMate-AI\bot.py`. Use a second private
   Telegram account to try the customer flow. All times are IST.

Send `/quote Vizag | 2026-12-18 18:00 | 2026-12-20 18:00` using future dates.
Then send `/rent Ravi | VIZ-01 | 2026-12-18 18:00 | 2026-12-20 18:00`.
The owner reviews the trip and base price. Approval confirms availability,
notifies the renter, writes the Rentals row and emails the owner. A decline
only notifies the renter. Repeat the same approval command to retry unfinished
deliveries. A network failure after Gmail accepts a message can produce a
duplicate on retry. The /promo command returns a draft in the owner's chat.

### Website exercise

Start `python AutoMate-AI/web.py` from the repository root and visit
`http://127.0.0.1:8765`. Choose dates, request a car and open **My bookings**.
The Telegram owner can enter `/pending` and approve the displayed request ID.
Open **My bookings** again to see the decision. Search Telegram for the same
car and dates to see how approval changes both channels. The offline walkthrough
also checks this using a temporary in-memory calendar and simulated deliveries.

### Owner review exercise

Start `python AutoMate-AI/admin.py` and sign in at `http://127.0.0.1:8766/`
with the key from `AutoMate-AI/local/admin-key.txt`. Review a demo booking
under **Awaiting review**, approve it, and check **Approved**. Set up the
Rentals worksheet using the portal instructions, choose **Check connection**
and retry any earlier approvals under **Awaiting Sheets sync**. The same
booking ID should appear just once in column A.

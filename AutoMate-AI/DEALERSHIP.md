# AutoMate AI dealership assistant

A local staff console for independent used-car dealerships. It qualifies a buyer,
shortlists up to three vehicles by price, saves a reply for owner review, and
tracks approved follow-ups. Daily course exercises live in the sibling Day folders.

## Run a demo on Windows

From the repository root:

```powershell
.\.venv\Scripts\python.exe -m pip install -r AutoMate-AI\requirements.txt
cd AutoMate-AI
..\.venv\Scripts\python.exe dealership.py new
```

Try buyer alias Ravi and enquiry “Manual petrol hatchback in Vizag within six lakh”.
Enter 600000, Hatchback, Petrol, Manual and Vizag at the prompts. Leave timeline
blank or enter a purchase window. Confirm consent with `yes` to store the fictional
enquiry, then pick today for the follow-up date. The fictional
November 30 snapshot returns DEMO-01. Read the draft and use the lead ID printed
by the app in the following commands (the first lead has ID 1).

```powershell
..\.venv\Scripts\python.exe dealership.py review 1
..\.venv\Scripts\python.exe dealership.py pipeline
..\.venv\Scripts\python.exe dealership.py due
..\.venv\Scripts\python.exe dealership.py done 1
```

Approval releases the draft for staff to copy. Staff handle delivery. The due list
contains approved, unfinished follow-ups dated today or earlier. The SQLite file
in the ignored local directory preserves drafts, decisions and follow-ups across
sessions. Use this local single-staff demo with fictional enquiries.

## Model-assisted intake and dealer inventory

For AI extraction, set GROQ_API_KEY in a private .env beside dealership.py, then run
`python dealership.py new --ai` with the environment active. This sends the enquiry text
to Groq. Staff can correct each proposed field before matching. AUTOMATE_MODEL
can override the default openai/gpt-oss-120b. Manual intake works offline.

Use `python dealership.py new --inventory path/to/stock.csv` for a dealer-provided CSV
following demo_inventory.csv. Supply whole-rupee prices and ISO dates. Matching
uses the current date for supplied files and the labelled snapshot date for demo
data. It skips unavailable, duplicate-ID, incomplete, future-dated and older-than-seven-day
records. Budget is required. Body type, fuel, transmission and location are optional
exact filters. Purchase timeline is recorded for staff. Confirm availability with
the dealer before sharing the draft.

## Sessions 1–7 in the dealership project

| Sessions | Staff workflow |
| --- | --- |
| 1–3 | Run `python dealership.py chat` for the English-language Groq assistant, structured intake, conversation history and tool calls. |
| 4 | Search inventory, calculate EMI and save a consented lead. Choose local CSV or a dealer-owned Google Sheet. |
| 5 | Index approved PDFs locally and retrieve cited passages. Each chat thread has its own short-term memory. |
| 6 | The LangGraph-backed LangChain agent routes requests to inventory, finance and policy tools. General questions use the model directly. |
| 7 | Staff review a saved draft across terminal sessions, approve or decline it, then track approved follow-ups. |

Run these examples from this folder with the virtual environment active.

```powershell
python dealership.py emi 600000 100000 10 60
python dealership.py index-pdfs "C:\Dealer\ApprovedPolicies"
python dealership.py policy "What is the inspection policy?"
python dealership.py chat
```

Chroma downloads its MiniLM embedding model on first use. Indexing extracts
selectable PDF text, chunks it by page and activates the new corpus after a
successful build. The policy command prints up to three relevant excerpts with
filenames and pages. Chat can use those excerpts to draft an answer. With chat
enabled, buyer messages and retrieved tool results go to Groq. Use `/new` to
start another buyer thread and `/quit` to exit. Conversation history ends when
the process exits. SQLite leads and the local PDF index persist.

For Sheets, supply `AUTOMATE_SHEET_ID` and `GOOGLE_APPLICATION_CREDENTIALS`
(a path to a private service-account JSON outside the repository) in the local
`.env`. Share the workbook with the service account. Inventory lookup needs
read access. Lead export needs write access. Use the Inventory and Leads headers
from [the Day 4 exercise](https://github.com/DangerRohit84/24B11AI084_DriveReady_OPC_2026/blob/5878ad7/Day-04/README.md). Inventory also accepts a
`body_type` column, required for a positive body-type match.

```powershell
python dealership.py new --sheet
python dealership.py chat --sheet
python dealership.py sync-lead 1
```

Export checks staff approval and asks for the buyer's consent to share the lead.
It uses a stable lead ID for retries. Customer delivery remains a staff action.
Run the offline integration tests with `python -m unittest test_sessions`.

"""Local owner portal for the shared rental calendar."""
import argparse
from contextlib import closing
import hmac
import json
from pathlib import Path
import secrets
import sqlite3
from gspread.exceptions import APIError
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

from rentals import connect, decide, return_car
from sheet_sync import ROOT, exported, settings, worksheet, write_sheet


def owner_key():
    path = ROOT / "local" / "admin-key.txt"
    path.parent.mkdir(exist_ok=True)
    try:
        with path.open("x", encoding="ascii") as file:
            file.write(secrets.token_urlsafe(32))
    except FileExistsError:
        pass
    key = path.read_text(encoding="ascii").strip()
    if len(key) < 32:
        raise ValueError("Owner key file is incomplete.")
    return key


def dashboard(db):
    config = settings()
    synced = exported(config[0])
    rows = db.execute("""SELECT r.id,r.alias,r.pickup,r.dropoff,r.status,r.total,f.model,r.phone
        FROM booking_history r JOIN fleet f ON f.id=r.vehicle
        ORDER BY r.id DESC""")
    return {"configured": all(config), "rows": [dict(row, synced=row["id"] in synced) for row in rows]}


def dispatch(db, action, args):
    if action == "list":
        return dashboard(db)
    if action == "check":
        if not all(settings()):
            raise ValueError("Set the workbook ID and JSON key path in AutoMate-AI/.env first.")
        config = settings()
        tab = worksheet(config)
        tab.get("A1:F1")
        metadata = tab.client.request("get", f"https://www.googleapis.com/drive/v3/files/{config[0]}",
                                      params={"fields":"capabilities(canEdit)", "supportsAllDrives":"true"}).json()
        if metadata.get("capabilities", {}).get("canEdit") is False:
            return {"message": "Read-only access. Share the workbook with the service account as Editor, then retry sync."}
        return {"message": "Workbook is editable. Use Sync to Sheets on an approved booking to verify the Rentals tab."}
    number = int(args.get("id", 0))
    if action == "return":
        return_car(db, number, owner=True)
        return {"message": f"Booking #{number} returned."}
    if action in ("approve", "decline"):
        status = decide(db, number, action == "approve")
        if status == "declined":
            return {"message": f"Request #{number} declined."}
    row = db.execute("SELECT * FROM requests WHERE id=? AND status='approved'", (number,)).fetchone()
    if row is None:
        raise ValueError("Select an approved request to sync.")
    try:
        sent = write_sheet(row)
    except APIError as error:
        if error.response.status_code == 403:
            return {"message": f"Request #{number} approved. Google refused the write (403). Check Editor sharing and protected ranges on Rentals, then retry."}
        return {"message": f"Request #{number} approved. Google Sheets returned HTTP {error.response.status_code}. Retry sync."}
    except Exception:
        return {"message": f"Request #{number} approved. Sync needs a retry. Check the key, APIs, Rentals tab and Editor access."}
    note = "Synced to Rentals." if sent else "Waiting for Sheets setup."
    return {"message": f"Request #{number} approved. {note}"}


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT / "admin_ui"), **kwargs)

    def list_directory(self, path):
        self.send_error(404)

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Frame-Options", "DENY")
        super().end_headers()

    def reply(self, code, payload):
        data = json.dumps(payload).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        action = self.path.removeprefix("/api/")
        if self.path != "/api/" + action or action not in {"list","check","approve","decline","sync","return"}:
            return self.reply(404, {"error":"Unknown action."})
        supplied = self.headers.get("Authorization", "").encode()
        if not hmac.compare_digest(supplied, self.server.authorization):
            return self.reply(401, {"error":"Enter the owner key from the local admin-key.txt file."})
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 1024:
                raise ValueError("Invalid request size.")
            args = json.loads(self.rfile.read(size))
            if not isinstance(args, dict):
                raise ValueError("Invalid request.")
            with closing(connect(self.server.database)) as db:
                result = dispatch(db, action, args)
            self.reply(200, result)
        except (TypeError, ValueError) as error:
            self.reply(400, {"error":str(error)})
        except sqlite3.Error:
            self.reply(503, {"error":"Calendar busy. Refresh before retrying."})
        except Exception:
            self.reply(503, {"error":"Could not reach the Rentals tab. Check the JSON key, workbook ID, API access and sharing."})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=ROOT / "local" / "rental-demo.sqlite3")
    parser.add_argument("--port", type=int, default=8766)
    args = parser.parse_args()
    args.db.parent.mkdir(exist_ok=True, parents=True)
    with ThreadingHTTPServer(("127.0.0.1", args.port), Handler) as server:
        server.database = args.db
        server.authorization = ("Bearer " + owner_key()).encode()
        print(f"Owner portal at http://127.0.0.1:{args.port}", flush=True)
        server.serve_forever()

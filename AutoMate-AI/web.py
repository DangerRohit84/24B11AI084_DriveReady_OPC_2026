"""Browser rental desk, sharing the Telegram and operator calendar."""
import argparse
from contextlib import closing
from http import HTTPStatus
from http.cookies import SimpleCookie, CookieError
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import re
import secrets
import sqlite3
from urllib.parse import urlsplit

from rentals import connect, quotes, request, return_car, cancel_booking

ROOT = Path(__file__).resolve().parent


class Desk(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT / "site" / "dist"), **kwargs)

    def list_directory(self, path):
        self.send_error(HTTPStatus.NOT_FOUND)

    def reply(self, status, data, session=None):
        body = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        if session:
            self.send_header("Set-Cookie", f"rental_session={session}; HttpOnly; SameSite=Strict; Path=/api/; Max-Age=2592000")
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        path = urlsplit(self.path).path
        if path not in {"/api/quote", "/api/book", "/api/bookings", "/api/ask", "/api/return", "/api/cancel"}:
            return self.reply(404, {"error": "Unknown endpoint."})
        if self.headers.get_content_type() != "application/json":
            return self.reply(415, {"error": "Send a JSON request."})
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 4096:
                raise ValueError("Invalid request size.")
            args = json.loads(self.rfile.read(length))
            if not isinstance(args, dict) or not all(isinstance(v, str) for v in args.values()):
                raise ValueError("Invalid booking fields.")
            cookies = SimpleCookie(self.headers.get("Cookie", ""))
            key = cookies.get("rental_session")
            session = key.value if key and re.fullmatch(r"[A-Za-z0-9_-]{43}", key.value) else None
            with closing(connect(self.server.database)) as db:
                if path == "/api/bookings":
                    session = session or secrets.token_urlsafe(32)
                    result = [dict(r) for r in db.execute("""SELECT r.id,r.vehicle,f.model,r.pickup,r.dropoff,r.total,r.status
                        FROM booking_history r JOIN fleet f ON f.id=r.vehicle
                        WHERE session=? ORDER BY r.id DESC LIMIT 20""", (session,))]
                elif path == "/api/cancel":
                    result = {"status": cancel_booking(db, int(args["id"]), session=session)}
                elif path == "/api/return":
                    result = {"status": return_car(db, int(args["id"]), session=session)}
                elif path == "/api/ask":
                    from rental_chat import answer
                    result = {"answer": answer(db, args)}
                elif path == "/api/quote":
                    result = [dict(r) for r in quotes(db, "Vizag", args["pickup"], args["dropoff"])]
                else:
                    if not session:
                        raise ValueError("Enable browser cookies and refresh before submitting.")
                    alias = args["alias"].strip()
                    if not 1 <= len(alias) <= 80:
                        raise ValueError("Enter a name or alias up to 80 characters.")
                    token = args["token"]
                    if not re.fullmatch(r"[A-Za-z0-9-]{16,64}", token):
                        raise ValueError("Refresh the booking form.")
                    try:
                        number = request(db, alias, args["vehicle"], args["pickup"], args["dropoff"], web=(session, token), phone=args.get("phone", ""))
                    except sqlite3.IntegrityError:
                        previous = db.execute("SELECT booking FROM web_requests WHERE session=? AND token=?", (session, token)).fetchone()
                        if not previous:
                            raise
                        number = previous[0]
                    result = {"id": number}
            self.reply(200, result, session if path == "/api/bookings" else None)
        except (ValueError, KeyError, CookieError) as error:
            self.reply(400, {"error": str(error)})
        except sqlite3.Error:
            self.reply(503, {"error": "Booking calendar is busy. Please retry."})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--db", type=Path, default=ROOT / "local" / "rental-demo.sqlite3")
    args = parser.parse_args()
    args.db.parent.mkdir(parents=True, exist_ok=True)
    with ThreadingHTTPServer(("127.0.0.1", args.port), Desk) as server:
        server.database = args.db
        print(f"Rental desk at http://127.0.0.1:{args.port}", flush=True)
        server.serve_forever()


if __name__ == "__main__":
    main()

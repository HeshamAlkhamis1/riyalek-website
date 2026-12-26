from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
import sqlite3

conn = sqlite3.connect("users.db")
conn.execute(
    "CREATE TABLE IF NOT EXISTS users (username TEXT UNIQUE, password TEXT)"
)


def register(username, password):
    if not username or not password:
        return False
    try:
        conn.execute("INSERT INTO users VALUES (?, ?)", (username, password))
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False


def login(username, password):
    row = conn.execute(
        "SELECT 1 FROM users WHERE username = ? AND password = ?",
        (username, password),
    ).fetchone()
    return row is not None


BUDGET_RULES = {
    "housing":        (25, 35, False),
    "food":           (10, 20, False),
    "transportation": (10, 20, False),
    "savings":        (10, 20, True),   
    "entertainment":  (5,  10, False),
    "utilities":      (3,  8,  False),
    "other":          (2,  5,  False),
}

def score_section(section: str, actual: float, tolerance: float = 15) -> float:
    """Score a single budget section out of 10.0."""
    if section not in BUDGET_RULES:
        raise ValueError(f"Unknown section: {section}")
    if tolerance <= 0:
        raise ValueError("Tolerance must be greater than 0.")

    min_pct, max_pct, allow_over = BUDGET_RULES[section]

    if actual < min_pct:
        diff = min_pct - actual
    elif actual > max_pct and not allow_over:
        diff = actual - max_pct
    else:
        diff = 0

    return round(max(0.0, (1 - diff / tolerance) * 10.0), 1)


def score_all_sections(actuals: dict[str, float], tolerance: float = 15) -> dict[str, float]:
    """Return a dict of individual scores out of 10.0 for each section."""
    return {
        section: score_section(section, actuals[section], tolerance)
        for section in BUDGET_RULES
        if section in actuals
    }


def change_password(username, password, new_password):
    if not 15 <= len(new_password) <= 256 or not login(username, password):
        return False
    conn.execute(
        "UPDATE users SET password = ? WHERE username = ?",
        (new_password, username),
    )
    conn.commit()
    return True














class Handler(BaseHTTPRequestHandler):
    def send_json(self, data, status=200):
        body = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path != "/":
            self.send_error(404)
            return
        html = Path(__file__).with_name("index_project.html").read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(html)

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        data = json.loads(self.rfile.read(length) or "{}")
        username = data.get("username", "").strip()
        password = data.get("password", "")

        if self.path == "/api/register":
            if register(username, password):
                self.send_json({"ok": True})
            else:
                self.send_json({"ok": False, "message": "Username already exists."})
        elif self.path == "/api/login":
            if login(username, password):
                self.send_json({"ok": True})
            else:
                self.send_json({"ok": False, "message": "Invalid username or password."})
        elif self.path == "/api/change-password":
            if change_password(username, password, data.get("newPassword", "")):
                self.send_json({"ok": True})
            else:
                self.send_json({"ok": False, "message": "Current password is incorrect."})
        elif self.path == "/api/score":
            scores = score_all_sections(data.get("actuals", {}))
            if len(scores) != len(BUDGET_RULES):
                self.send_json({"ok": False, "message": "Some budget sections are missing."}, 400)
                return
            self.send_json({
                "ok": True,
                "score": round(sum(scores.values()) / len(scores), 1),
                "scores": scores,
                "rules": BUDGET_RULES,
            })
        else:
            self.send_error(404)


if __name__ == "__main__":
    server = HTTPServer(("localhost", 8000), Handler)
    print("Running at http://localhost:8000")
    server.serve_forever()

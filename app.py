import argparse
import html
import json
import os
import socket
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

APP_VERSION = os.environ.get("APP_VERSION", "v3")
PORT = int(os.environ.get("PORT", "8080"))
HOSTNAME = socket.gethostname()

# Non-sensitive configuration (injected from ConfigMap)
APP_TITLE = os.environ.get("APP_TITLE", "Cats vs Dogs")
ENVIRONMENT = os.environ.get("ENVIRONMENT", "production")
DEFAULT_BANNER = (
    "v2 Release: Enhanced UI & Rolling Update Live!"
    if APP_VERSION.lower() == "v2"
    else f"{APP_VERSION} Release: Kubernetes Configured Deployment"
)
WELCOME_BANNER = os.environ.get("WELCOME_BANNER", DEFAULT_BANNER)
DEFAULT_COLOR = "#0f766e" if APP_VERSION.lower() == "v2" else "#2563eb"
THEME_COLOR = os.environ.get("THEME_COLOR", DEFAULT_COLOR)

# Sensitive credentials (injected from Secret; never print DB_PASSWORD in logs or HTML)
DB_HOST = os.environ.get("DB_HOST", "not-configured")
DB_NAME = os.environ.get("DB_NAME", "not-configured")
DB_USER = os.environ.get("DB_USER", "not-configured")
DB_PASSWORD_SET = bool(os.environ.get("DB_PASSWORD", ""))

votes = {"cats": 0, "dogs": 0}


def get_config_summary() -> dict:
    return {
        "version": APP_VERSION,
        "pod": HOSTNAME,
        "configmap": {
            "app_title": APP_TITLE,
            "welcome_banner": WELCOME_BANNER,
            "theme_color": THEME_COLOR,
            "environment": ENVIRONMENT,
        },
        "secret": {
            "db_host": DB_HOST,
            "db_name": DB_NAME,
            "db_user": DB_USER,
            "db_password_configured": DB_PASSWORD_SET,
        },
    }


def render_html() -> str:
    safe_title = html.escape(APP_TITLE)
    safe_banner = html.escape(WELCOME_BANNER)
    safe_env = html.escape(ENVIRONMENT)
    safe_color = html.escape(THEME_COLOR)
    safe_db_host = html.escape(DB_HOST)
    safe_db_name = html.escape(DB_NAME)
    safe_db_user = html.escape(DB_USER)
    pw_status = "Configured (hidden)" if DB_PASSWORD_SET else "Not configured"

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{safe_title} ({APP_VERSION})</title>
  <style>
    body {{
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      background: #f8fafc;
      color: #0f172a;
      margin: 0;
      padding: 40px 16px;
      display: flex;
      justify-content: center;
    }}
    .card {{
      background: #ffffff;
      border-radius: 16px;
      box-shadow: 0 10px 25px rgba(15, 23, 42, 0.08);
      max-width: 580px;
      width: 100%;
      padding: 32px;
      text-align: center;
    }}
    .badge {{
      display: inline-block;
      background: #e2e8f0;
      color: {safe_color};
      font-weight: 600;
      padding: 6px 14px;
      border-radius: 999px;
      font-size: 0.85rem;
      margin-bottom: 12px;
    }}
    h1 {{
      margin: 8px 0 8px;
      font-size: 2rem;
    }}
    .meta {{
      color: #475569;
      font-size: 0.9rem;
      margin-bottom: 24px;
    }}
    .buttons {{
      display: flex;
      gap: 16px;
      justify-content: center;
      margin-bottom: 24px;
    }}
    button {{
      flex: 1;
      padding: 16px 20px;
      font-size: 1.1rem;
      font-weight: 600;
      border: 2px solid {safe_color};
      border-radius: 12px;
      background: #ffffff;
      color: {safe_color};
      cursor: pointer;
      transition: all 0.15s ease;
    }}
    button:hover {{
      background: {safe_color};
      color: #ffffff;
    }}
    .stats {{
      display: flex;
      justify-content: space-around;
      background: #f1f5f9;
      border-radius: 12px;
      padding: 16px;
      font-size: 1.05rem;
      margin-bottom: 20px;
    }}
    .count {{
      font-size: 1.6rem;
      font-weight: 700;
      color: {safe_color};
    }}
    .config-box {{
      text-align: left;
      background: #f8fafc;
      border: 1px solid #e2e8f0;
      border-radius: 12px;
      padding: 14px 16px;
      font-size: 0.85rem;
      color: #334155;
      line-height: 1.6;
    }}
  </style>
</head>
<body>
  <div class="card">
    <div class="badge">{safe_banner}</div>
    <h1>{safe_title}</h1>
    <div class="meta">
      Version: <strong>{APP_VERSION}</strong> &bull;
      Env: <strong>{safe_env}</strong> &bull;
      Pod: <strong>{HOSTNAME}</strong>
    </div>
    <div class="buttons">
      <button onclick="vote('cats')">Vote Cats</button>
      <button onclick="vote('dogs')">Vote Dogs</button>
    </div>
    <div class="stats">
      <div>
        <div>Cats</div>
        <div id="cats-count" class="count">{votes['cats']}</div>
      </div>
      <div>
        <div>Dogs</div>
        <div id="dogs-count" class="count">{votes['dogs']}</div>
      </div>
    </div>
    <div class="config-box">
      <strong>Injected Configuration (No Image Rebuild Required):</strong><br />
      DB Host: <code>{safe_db_host}</code> &bull;
      DB Name: <code>{safe_db_name}</code><br />
      DB User: <code>{safe_db_user}</code> &bull;
      DB Password: <code>{pw_status}</code>
    </div>
  </div>
  <script>
    async function vote(choice) {{
      const res = await fetch('/api/vote?choice=' + choice, {{ method: 'POST' }});
      const data = await res.json();
      document.getElementById('cats-count').textContent = data.votes.cats;
      document.getElementById('dogs-count').textContent = data.votes.dogs;
    }}
  </script>
</body>
</html>
"""


class CatsVsDogsHandler(BaseHTTPRequestHandler):
    def _send_json(self, status_code: int, payload: dict) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/health":
            self._send_json(
                200,
                {
                    "status": "ok",
                    "version": APP_VERSION,
                    "pod": HOSTNAME,
                    "environment": ENVIRONMENT,
                },
            )
            return
        if parsed.path == "/api/config":
            self._send_json(200, get_config_summary())
            return
        if parsed.path == "/api/stats":
            self._send_json(
                200,
                {"version": APP_VERSION, "pod": HOSTNAME, "votes": votes},
            )
            return
        if parsed.path == "/":
            body = render_html().encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        self._send_json(404, {"error": "Not found"})

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/api/vote":
            query = dict(
                pair.split("=", 1)
                for pair in parsed.query.split("&")
                if "=" in pair
            )
            choice = query.get("choice", "")
            if choice not in votes:
                self._send_json(400, {"error": "choice must be 'cats' or 'dogs'"})
                return
            votes[choice] += 1
            self._send_json(
                200,
                {"version": APP_VERSION, "pod": HOSTNAME, "votes": votes},
            )
            return

        self._send_json(404, {"error": "Not found"})


def run_task(task: str) -> None:
    now = datetime.now(timezone.utc).isoformat()
    if task == "init":
        print(f"[{now}] [JOB:init] Starting one-time Cats vs Dogs initialization...")
        print(
            f"[{now}] [JOB:init] Target DB={DB_HOST}/{DB_NAME} user={DB_USER} "
            f"password_configured={DB_PASSWORD_SET}"
        )
        print(f"[{now}] [JOB:init] Schema verified and initial seed data ready.")
    elif task == "cleanup":
        print(f"[{now}] [CRONJOB:cleanup] Running scheduled maintenance & cleanup...")
        print(
            f"[{now}] [CRONJOB:cleanup] Env={ENVIRONMENT} DB={DB_HOST}/{DB_NAME} "
            f"pruned stale sessions and archived vote logs."
        )


def main() -> None:
    parser = argparse.ArgumentParser(description="Cats vs Dogs web app and tasks")
    parser.add_argument(
        "--task",
        choices=["init", "cleanup"],
        help="Run a background task instead of starting the HTTP server",
    )
    args = parser.parse_args()

    if args.task:
        run_task(args.task)
        return

    server = ThreadingHTTPServer(("0.0.0.0", PORT), CatsVsDogsHandler)
    print(f"Cats vs Dogs {APP_VERSION} listening on port {PORT} (pod: {HOSTNAME})")
    server.serve_forever()


if __name__ == "__main__":
    main()

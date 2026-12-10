"""Demo app: Keycloak login and Odoo data.

Standard library only. Run with ``task start-app``.
"""

import base64
import hashlib
import hmac
import html
import json
import os
import secrets
import time
import urllib.error
import urllib.parse
import urllib.request
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

KEYCLOAK_URL = os.environ.get("KEYCLOAK_URL", "http://localhost:8080").rstrip("/")
REALM = os.environ.get("KEYCLOAK_REALM", "Customer")
CLIENT_ID = os.environ.get("APP_CLIENT_ID", "ocad-app")
CLIENT_SECRET = os.environ.get("APP_CLIENT_SECRET", "")
APP_URL = os.environ.get("APP_URL", "http://localhost:3000").rstrip("/")
APP_PORT = int(os.environ.get("APP_PORT", "3000"))
ODOO_URL = os.environ.get("ODOO_URL", "http://localhost:8069").rstrip("/")
ODOO_DB = os.environ.get("ODOO_DB", "18.0")
COOKIE_SECRET = os.environ.get("APP_COOKIE_SECRET", secrets.token_hex(32))

ISSUER = f"{KEYCLOAK_URL}/realms/{REALM}"
AUTHORIZE_ENDPOINT = f"{ISSUER}/protocol/openid-connect/auth"
TOKEN_ENDPOINT = f"{ISSUER}/protocol/openid-connect/token"
LOGOUT_ENDPOINT = f"{ISSUER}/protocol/openid-connect/logout"
REDIRECT_URI = f"{APP_URL}/callback"

SESSION_COOKIE = "app_session"
STATE_COOKIE = "app_state"


# --- helpers ---------------------------------------------------------------


def http_json(url, data=None, headers=None, method=None):
    """POST form data or return the decoded JSON response."""
    body = urllib.parse.urlencode(data).encode() if data else None
    request = urllib.request.Request(
        url, data=body, headers=headers or {}, method=method or ("POST" if body else "GET")
    )
    with urllib.request.urlopen(request, timeout=15) as response:
        return json.loads(response.read() or b"{}")


def token_request(data):
    return http_json(
        TOKEN_ENDPOINT,
        data,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )


def sign(value):
    return hmac.new(COOKIE_SECRET.encode(), value.encode(), hashlib.sha256).hexdigest()


def encode_session(data):
    payload = base64.urlsafe_b64encode(json.dumps(data).encode()).decode()
    return f"{payload}.{sign(payload)}"


def decode_session(value):
    payload, _, signature = (value or "").partition(".")
    if not payload or not hmac.compare_digest(signature, sign(payload)):
        return None
    return json.loads(base64.urlsafe_b64decode(payload))


def decode_jwt_claims(token):
    """Decode the JWT payload for display. Never trust it for authorization."""
    try:
        segment = token.split(".")[1]
        return json.loads(base64.urlsafe_b64decode(segment + "=" * (-len(segment) % 4)))
    except (IndexError, ValueError):
        return {}


class OdooError(Exception):
    pass


class Odoo:
    """Thin Odoo JSON-RPC client bound to the provided database and session cookie."""

    def __init__(self, session_id=None):
        self.session_id = session_id

    def _headers(self):
        headers = {"Content-Type": "application/json"}
        if self.session_id:
            headers["Cookie"] = f"session_id={self.session_id}"
        return headers

    def rpc(self, model, method, args, kwargs=None):
        """Call a model method through the Odoo web JSON-RPC endpoint."""
        payload = {
            "jsonrpc": "2.0",
            "method": "call",
            "params": {
                "model": model,
                "method": method,
                "args": args,
                "kwargs": kwargs or {},
            },
        }
        request = urllib.request.Request(
            f"{ODOO_URL}/web/dataset/call_kw",
            data=json.dumps(payload).encode(),
            headers=self._headers(),
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=15) as response:
                body = json.loads(response.read() or b"{}")
        except urllib.error.URLError as error:
            raise OdooError(f"Odoo is not reachable: {error.reason}")
        except ValueError:
            raise OdooError("Odoo returned an invalid response.")
        if "error" in body:
            message = body["error"].get("data", {}).get("message") or body["error"].get("message")
            raise OdooError(message)
        return body.get("result")

    def exchange_token(self, access_token):
        """Create an Odoo session from the Keycloak token and return its cookie value."""
        request = urllib.request.Request(
            f"{ODOO_URL}/keycloak/session",
            data=b"",
            headers={"Authorization": f"Bearer {access_token}"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=15) as response:
                cookie = SimpleCookie(response.headers.get("Set-Cookie", ""))
                user = json.loads(response.read() or b"{}")
        except urllib.error.HTTPError as error:
            raw = error.read().decode(errors="replace")
            try:
                detail = json.loads(raw).get("error_description", error.reason)
            except ValueError:
                detail = f"HTTP {error.code}: {raw[:200] or error.reason}"
            raise OdooError(f"Odoo rejected the token: {detail}")
        except urllib.error.URLError as error:
            raise OdooError(f"Odoo is not reachable: {error.reason}")
        if "session_id" not in cookie:
            raise OdooError("Odoo did not return a session cookie.")
        return cookie["session_id"].value, user


# --- HTML ------------------------------------------------------------------


def layout(title, content, user=None):
    if user:
        account_url = f"{KEYCLOAK_URL}/realms/{REALM}/account"
        chip = (
            '<details class="menu">'
            f'<summary>{html.escape(user["name"])}</summary>'
            '<div class="menu-list">'
            f'<a href="{html.escape(account_url)}" target="_blank" rel="noopener">Manage Account</a>'
            '<a href="/logout">Log out</a>'
            "</div>"
            "</details>"
        )
    else:
        chip = '<a class="button" href="/login">Login with Keycloak</a>'
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{html.escape(title)} · Customer</title>
  <script src="https://unpkg.com/htmx.org@2.0.4" defer></script>
  <link rel="stylesheet" href="/style.css">
</head>
<body>
  <header>
    <div class="bar">
      <a class="brand" href="/">Customer</a>
      {chip}
    </div>
  </header>
  <main>{content}</main>
</body>
</html>"""


def login_page(message=""):
    return layout(
        "Login",
        f"""
        <section class="card">
          <h1>Keycloak + Odoo</h1>
          <p>Sign in with Keycloak. The app exchanges the access token for an
          Odoo session and reads the data as the linked Odoo user.</p>
          {f'<p class="error">{html.escape(message)}</p>' if message else ''}
          <a class="button" href="/login">Login with Keycloak</a>
        </section>
        """,
    )


def data_page(user, token_claims):
    return layout(
        "Data",
        f"""
        <section class="card">
          <h1>Hello {html.escape(user['name'])}</h1>
          <p>Signed in with Keycloak, reading data from Odoo as
          <code>{html.escape(user['odoo_login'])}</code>.</p>
          <div hx-get="/partial/data" hx-trigger="load" hx-swap="innerHTML">
            <p class="muted">Loading Odoo data…</p>
          </div>
        </section>
        <section class="card">
          <h2>Access token claims</h2>
          <dl>
            <dt>issuer</dt><dd>{html.escape(token_claims.get('iss', ''))}</dd>
            <dt>subject</dt><dd>{html.escape(token_claims.get('sub', ''))}</dd>
            <dt>audience</dt><dd>{html.escape(str(token_claims.get('aud', '')))}</dd>
            <dt>expires</dt><dd>{time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(token_claims.get('exp', 0)))}</dd>
          </dl>
        </section>
        """,
        user,
    )


def data_partial(partners):
    rows = "".join(
        f"<tr><td>{partner['id']}</td><td>{html.escape(partner['name'] or '')}</td>"
        f"<td>{html.escape(partner['email'] or '')}</td>"
        f"<td>{html.escape(partner['country_id'][1] if partner['country_id'] else '')}</td></tr>"
        for partner in partners
    )
    return f"""
    <table>
      <thead><tr><th>ID</th><th>Name</th><th>Email</th><th>Country</th></tr></thead>
      <tbody>{rows or '<tr><td colspan="4">No partners.</td></tr>'}</tbody>
    </table>
    <p class="muted">{len(partners)} partners read from Odoo.</p>
    """


STYLE = r"""
/* Mirrors the Zensical/Material theme of https://keycloak.build (indigo, default scheme). */
:root {
  --accent: #4051b5;
  --accent-light: #5d6cc0;
  --link: #5488e8;
  --fg: #000000de;
  --fg-muted: #0000008c;
  --bg: #fff;
  --bg-alt: #f5f5f5;
  --border: #e0e0e0;
  --code-bg: #f5f5f5;
}
* { box-sizing: border-box; }
body { margin: 0; font: 16px/1.6 "Inter", system-ui, -apple-system, sans-serif;
  letter-spacing: -.01em; background: var(--bg); color: var(--fg); }
a { color: var(--link); }

/* Header: Material's sticky top bar. */
header { position: sticky; top: 0; z-index: 4; background: var(--bg); }
.bar { display: flex; align-items: center; justify-content: space-between;
  gap: .5rem; min-height: 3.5rem; max-width: 61rem; margin: 0 auto; padding: .5rem 1rem; }
.brand { font-size: 1rem; font-weight: 700; letter-spacing: -.025em;
  text-decoration: none; color: var(--fg); }

/* User menu in the top bar. */
.menu { position: relative; flex: none; }
.menu summary { display: inline-flex; align-items: center; gap: .3rem; list-style: none;
  cursor: pointer; padding: .2rem .5rem; border-radius: .4rem; font-size: 1rem;
  color: var(--fg-muted); }
.menu summary::-webkit-details-marker { display: none; }
.menu summary::after { content: "\25be"; }
.menu summary:hover { background: var(--bg-alt); color: var(--fg); }
.menu-list { position: absolute; right: 0; top: calc(100% + .3rem); z-index: 10;
  min-width: 10rem; display: grid; padding: .3rem; background: var(--bg);
  border: 1px solid var(--border); border-radius: .4rem; box-shadow: 0 .2rem .6rem rgb(0 0 0 / 12%); }
.menu-list a { padding: .35rem .6rem; border-radius: .3rem; color: var(--fg);
  text-decoration: none; font-size: 1rem; }
.menu-list a:hover { background: var(--bg-alt); }

/* Content column, same width as the Material grid. */
main { max-width: 61rem; margin: 0 auto; padding: 1.5rem 1rem 3rem; display: grid; gap: 1rem; }
.card { display: grid; gap: .75rem; }
h1 { font-size: 1.75rem; line-height: 1.3; margin: 0 0 .25rem; letter-spacing: 0; }
h2 { font-size: 1.25rem; margin: .25rem 0; }
p { margin: 0; font-size: 1rem; }

.button { display: inline-block; padding: .45rem .9rem; border-radius: .3rem; width: fit-content;
  background: var(--accent); color: #fff; text-decoration: none; font-size: 1rem;
  line-height: 1.4; font-weight: 500; transition: background-color 125ms; }
.button:hover { background: var(--accent-light); }
.button.ghost { background: transparent; color: var(--accent);
  box-shadow: 0 0 0 .05rem var(--accent) inset; }
.button.ghost:hover { background: var(--bg-alt); }

.error { color: #b91c1c; background: #fee2e2; padding: .55rem .75rem;
  border-radius: .3rem; font-size: .95rem; }
.muted { color: var(--fg-muted); font-size: .9rem; }
code { padding: .2em .4em; font-size: .85em; background: var(--code-bg); border-radius: .2rem;
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }
table { width: 100%; border-collapse: collapse; font-size: .95rem; }
th, td { text-align: left; padding: .4rem .5rem; border-bottom: 1px solid var(--border); }
th { color: var(--fg-muted); font-weight: 500; }
dt { font-weight: 600; font-size: .95rem; }
dd { margin: 0 0 .5rem; font-size: .9rem; color: var(--fg-muted); word-break: break-all; }
"""


# --- request handler -------------------------------------------------------


class App(BaseHTTPRequestHandler):
    server_version = "CustomerApp/0.1"

    def log_message(self, fmt, *args):
        print(f"{self.address_string()} - {fmt % args}")

    # response helpers

    def send_body(self, status, body, content_type="text/html; charset=utf-8", cookies=()):
        payload = body.encode() if isinstance(body, str) else body
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        for cookie in cookies:
            self.send_header("Set-Cookie", cookie)
        self.end_headers()
        self.wfile.write(payload)

    def redirect(self, location, cookies=()):
        self.send_response(303)
        self.send_header("Location", location)
        for cookie in cookies:
            self.send_header("Set-Cookie", cookie)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def cookie(self, name):
        return SimpleCookie(self.headers.get("Cookie", "")).get(name)

    def session(self):
        cookie = self.cookie(SESSION_COOKIE)
        return decode_session(cookie.value) if cookie else None

    # routes

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        query = urllib.parse.parse_qs(parsed.query)
        routes = {
            "/": self.index,
            "/style.css": self.style,
            "/login": self.login,
            "/callback": lambda: self.callback(query),
            "/logout": self.logout,
            "/partial/data": self.partial_data,
        }
        route = routes.get(parsed.path)
        if not route:
            self.send_body(404, layout("Not found", "<section class='card'><h1>Not found</h1></section>"))
            return
        route()

    def index(self):
        session = self.session()
        if not session:
            self.send_body(200, login_page())
            return
        claims = decode_jwt_claims(session["access_token"])
        self.send_body(200, data_page(session, claims))
    def style(self):
        self.send_body(200, STYLE, "text/css; charset=utf-8")

    def login(self):
        if not CLIENT_SECRET:
            self.send_body(
                500,
                login_page("The app client secret is not configured. Run the setup notebook."),
            )
            return
        state = secrets.token_urlsafe(24)
        verifier = secrets.token_urlsafe(48)
        challenge = (
            base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
        )
        params = {
            "client_id": CLIENT_ID,
            "redirect_uri": REDIRECT_URI,
            "response_type": "code",
            "scope": "openid profile email",
            "state": state,
            "code_challenge": challenge,
            "code_challenge_method": "S256",
        }
        state_cookie = (
            f"{STATE_COOKIE}={encode_session({'state': state, 'verifier': verifier})}; "
            "Path=/; HttpOnly; SameSite=Lax; Max-Age=600"
        )
        self.redirect(f"{AUTHORIZE_ENDPOINT}?{urllib.parse.urlencode(params)}", [state_cookie])

    def callback(self, query):
        if query.get("error"):
            self.send_body(400, login_page(query.get("error_description", ["Login failed."])[0]))
            return

        state_cookie = self.cookie(STATE_COOKIE)
        pending = decode_session(state_cookie.value) if state_cookie else None
        if not pending or pending["state"] != (query.get("state") or [""])[0]:
            self.send_body(400, login_page("Invalid login state. Please try again."))
            return

        try:
            tokens = token_request(
                {
                    "grant_type": "authorization_code",
                    "code": query["code"][0],
                    "redirect_uri": REDIRECT_URI,
                    "client_id": CLIENT_ID,
                    "client_secret": CLIENT_SECRET,
                    "code_verifier": pending["verifier"],
                }
            )
        except urllib.error.HTTPError as error:
            raw = error.read().decode(errors="replace")
            try:
                detail = json.loads(raw).get("error_description", error.reason)
            except ValueError:
                detail = f"HTTP {error.code}"
            self.send_body(400, login_page(f"Token exchange failed: {detail}"))
            return
        except urllib.error.URLError as error:
            self.send_body(502, login_page(f"Keycloak is not reachable: {error.reason}"))
            return

        try:
            odoo_session_id, user = Odoo().exchange_token(tokens["access_token"])
        except (OdooError, KeyError) as error:
            print(f"Session exchange failed: {error}")
            self.send_body(502, login_page(str(error)))
            return

        session = {
            "name": user["name"],
            "login": user["login"],
            "odoo_login": user["login"],
            "odoo_session_id": odoo_session_id,
            "access_token": tokens["access_token"],
            "refresh_token": tokens.get("refresh_token"),
        }
        cookies = [
            f"{SESSION_COOKIE}={encode_session(session)}; Path=/; HttpOnly; SameSite=Lax",
            f"{STATE_COOKIE}=; Path=/; Max-Age=0",
        ]
        self.redirect("/", cookies)

    def logout(self):
        session = self.session() or {}
        cookies = [f"{SESSION_COOKIE}=; Path=/; Max-Age=0"]
        location = "/"
        if session.get("refresh_token"):
            params = {
                "client_id": CLIENT_ID,
                "client_secret": CLIENT_SECRET,
                "post_logout_redirect_uri": f"{APP_URL}/",
            }
            logout_url = f"{LOGOUT_ENDPOINT}?{urllib.parse.urlencode(params)}"
            self.redirect(logout_url, cookies)
            return
        self.redirect(location, cookies)

    def partial_data(self):
        session = self.session()
        if not session:
            self.send_body(401, "<p class='error'>Not signed in.</p>")
            return
        try:
            partners = Odoo(session["odoo_session_id"]).rpc(
                "res.partner",
                "search_read",
                [[["is_company", "=", True]]],
                {"fields": ["id", "name", "email", "country_id"], "limit": 10},
            )
        except OdooError as error:
            self.send_body(502, f"<p class='error'>{html.escape(str(error))}</p>")
            return
        self.send_body(200, data_partial(partners[:10]))


if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", APP_PORT), App)
    print(f"App running on {APP_URL} (Keycloak realm {REALM}, Odoo {ODOO_URL})")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.server_close()

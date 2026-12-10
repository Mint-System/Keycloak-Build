"""Provision the Keycloak realm and the Odoo OAuth client for the demo app.

The functions are idempotent and are driven by ``proc/setup_keycloak_odoo_demo.ipynb``.
"""

import json
import os
import secrets
import urllib.error
import urllib.parse
import urllib.request

KEYCLOAK_URL = os.environ.get("KEYCLOAK_URL", "http://localhost:8080").rstrip("/")
KEYCLOAK_ADMIN_USER = os.environ.get("KEYCLOAK_ADMIN_USER", "admin")
KEYCLOAK_ADMIN_PASSWORD = os.environ.get("KEYCLOAK_ADMIN_PASSWORD", "admin")

ODOO_URL = os.environ.get("ODOO_URL", "http://localhost:8069").rstrip("/")
ODOO_DB = os.environ.get("ODOO_DB", "18.0")
ODOO_USER = os.environ.get("ODOO_USER", "admin")
ODOO_PASSWORD = os.environ.get("ODOO_PASSWORD", "admin")
# Address under which the Odoo container reaches Keycloak (shared Docker network).
ODOO_KEYCLOAK_URL = os.environ.get("ODOO_KEYCLOAK_URL", "http://keycloak:8080").rstrip("/")
# Odoo project that hosts the auth_keycloak_session module.
ODOO_PROJECT = os.environ.get("ODOO_PROJECT", os.path.expanduser("~/Odoo-Build"))
SERVER_WIDE_MODULE = "auth_keycloak_session"

REALM = "Customer"
DEMO_LOGIN = "demo"
DEMO_EMAIL = "demo@example.com"
# Keycloak generates the user id; the Odoo user is linked to it at setup time.

APP_CLIENT = "ocad-app"  # OIDC client of the htmx app, audience of the app token
ODOO_CLIENT = "ocad-odoo"  # OIDC client of the Odoo backend
ROLE = "odoo_user"

APP_ENV = os.path.join(os.path.dirname(os.path.dirname(__file__)), ".env")


# --- transport -------------------------------------------------------------


def request(method, url, data=None, headers=None, form=False):
    headers = dict(headers or {})
    body = None
    if data is not None:
        if form:
            body = urllib.parse.urlencode(data).encode()
            headers.setdefault("Content-Type", "application/x-www-form-urlencoded")
        else:
            body = json.dumps(data).encode()
            headers.setdefault("Content-Type", "application/json")
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as response:
            raw = response.read()
            return response.status, (json.loads(raw) if raw else None)
    except urllib.error.HTTPError as error:
        raw = error.read()
        return error.code, (json.loads(raw) if raw else None)


# --- keycloak --------------------------------------------------------------


class Keycloak:
    def __init__(self, base_url=KEYCLOAK_URL, realm=REALM):
        self.base_url = base_url
        self.realm = realm
        self.token = None

    def admin_token(self, user=KEYCLOAK_ADMIN_USER, password=KEYCLOAK_ADMIN_PASSWORD):
        _, body = request(
            "POST",
            f"{self.base_url}/realms/master/protocol/openid-connect/token",
            {"client_id": "admin-cli", "username": user, "password": password, "grant_type": "password"},
            form=True,
        )
        self.token = body["access_token"]
        return self.token

    def api(self, method, path, data=None):
        # ``path == ""`` addresses the realm itself; creation happens on the
        # collection endpoint because the realm does not exist yet.
        collection = f"{self.base_url}/admin/realms"
        url = collection if method == "POST" and path == "" else f"{collection}/{self.realm}{path}"
        status, body = request(
            method,
            url,
            data,
            {"Authorization": f"Bearer {self.token}"},
        )
        if status >= 400:
            raise RuntimeError(f"Keycloak {method} {path} failed: {status} {body}")
        return body

    # realm

    def realm_exists(self):
        status, _ = request(
            "GET",
            f"{self.base_url}/admin/realms/{self.realm}",
            headers={"Authorization": f"Bearer {self.token}"},
        )
        return status == 200

    def ensure_realm(self):
        if self.realm_exists():
            return False
        self.api(
            "POST",
            "",
            {
                "realm": self.realm,
                "enabled": True,
                "displayName": "Customer Demo",
                "registrationAllowed": False,
                "loginWithEmailAllowed": True,
                "accessTokenLifespan": 300,
                "ssoSessionIdleTimeout": 3600,
            },
        )
        return True

    # user

    def ensure_user_profile(self):
        """Declare the unmanaged attribute ``login`` in the user profile."""
        profile = self.api("GET", "/users/profile")
        if any(attribute["name"] == "login" for attribute in profile["attributes"]):
            return False
        profile["attributes"].append(
            {
                "name": "login",
                "displayName": "Odoo login",
                "permissions": {"view": ["admin"], "edit": ["admin"]},
                "multivalued": False,
            }
        )
        self.api("PUT", "/users/profile", profile)
        return True

    def users(self):
        return self.api("GET", "/users?exact=true&username=" + DEMO_LOGIN)

    def ensure_user(self, login=DEMO_LOGIN, email=DEMO_EMAIL):
        users = [user for user in self.users() if user["username"] == login]
        if users:
            return users[0]["id"], False
        self.api(
            "POST",
            "/users",
            {
                "username": login,
                "enabled": True,
                "email": email,
                "emailVerified": True,
                "firstName": "Demo",
                "lastName": "User",
                "attributes": {"login": [login]},
            },
        )
        # Keycloak generates the user id, read it back.
        return self.users()[0]["id"], True

    def set_password(self, user_id, login=DEMO_LOGIN):
        self.api(
            "PUT",
            f"/users/{user_id}/reset-password",
            {"type": "password", "value": login, "temporary": False},
        )

    # client

    def client(self, client_id):
        clients = self.api("GET", "/clients?clientId=" + client_id)
        return clients[0] if clients else None

    def ensure_client(self, payload):
        """Create or update a client and return (uuid, secret)."""
        existing = self.client(payload["clientId"])
        if existing:
            uuid = existing["id"]
            self.api(
                "PUT",
                f"/clients/{uuid}",
                {**existing, **payload},
            )
        else:
            self.api("POST", "/clients", payload)
            uuid = self.client(payload["clientId"])["id"]
        secret = self.api("GET", f"/clients/{uuid}/client-secret").get("value")
        return uuid, secret

    def protocol_mapper(self, client_uuid, name, mapper):
        mappers = self.api("GET", f"/clients/{client_uuid}/protocol-mappers/models")
        existing = next((item for item in mappers if item["name"] == name), None)
        if existing:
            self.api("PUT", f"/clients/{client_uuid}/protocol-mappers/models/{existing['id']}", {**existing, **mapper})
        else:
            self.api("POST", f"/clients/{client_uuid}/protocol-mappers/models", mapper)

    # role

    def ensure_role(self, name=ROLE):
        roles = self.api("GET", "/roles?search=" + name)
        if any(role["name"] == name for role in roles):
            return False
        self.api("POST", "/roles", {"name": name, "description": "May log in to Odoo via Keycloak."})
        return True

    def assign_role(self, user_id, name=ROLE):
        role = self.api("GET", f"/roles/{name}")
        self.api("POST", f"/users/{user_id}/role-mappings/realm", [{"id": role["id"], "name": role["name"]}])


def app_client_payload():
    return {
        "clientId": APP_CLIENT,
        "name": "Customer App",
        "enabled": True,
        "protocol": "openid-connect",
        "publicClient": False,
        "standardFlowEnabled": True,
        "implicitFlowEnabled": False,
        "directAccessGrantsEnabled": False,
        "serviceAccountsEnabled": False,
        "redirectUris": ["http://localhost:3000/callback"],
        "webOrigins": ["http://localhost:3000"],
        "attributes": {"post.logout.redirect.uris": "http://localhost:3000/*"},
    }


def odoo_client_payload():
    return {
        "clientId": ODOO_CLIENT,
        "name": "Odoo",
        "enabled": True,
        "protocol": "openid-connect",
        "publicClient": False,
        "standardFlowEnabled": True,
        "implicitFlowEnabled": False,
        "directAccessGrantsEnabled": True,
        "serviceAccountsEnabled": False,
        "redirectUris": [f"{ODOO_URL}/auth_oauth/signin"],
        "webOrigins": [ODOO_URL],
        "attributes": {"post.logout.redirect.uris": f"{ODOO_URL}/*"},
    }


def demo_attribute_mapper():
    """Expose the Keycloak user attribute ``login`` as ``login`` claim."""
    return {
        "name": "login",
        "protocol": "openid-connect",
        "protocolMapper": "oidc-usermodel-attribute-mapper",
        "consentRequired": False,
        "config": {
            "user.attribute": "login",
            "claim.name": "login",
            "jsonType.label": "String",
            "id.token.claim": "true",
            "access.token.claim": "true",
            "userinfo.token.claim": "true",
        },
    }


# --- odoo ------------------------------------------------------------------


class Odoo:
    def __init__(self, url=ODOO_URL, db=ODOO_DB, login=ODOO_USER, password=ODOO_PASSWORD):
        self.url = url
        self.db = db
        self.uid = self.call("common", "login", [db, login, password])
        if not self.uid:
            raise RuntimeError("Odoo login failed.")

    def call(self, service, method, args):
        status, body = request(
            "POST",
            f"{self.url}/jsonrpc",
            {"jsonrpc": "2.0", "method": "call", "params": {"service": service, "method": method, "args": args}},
        )
        if body and body.get("error"):
            raise RuntimeError(body["error"]["data"]["message"])
        return body["result"] if body else None

    def execute(self, model, method, *args):
        return self.call("object", "execute_kw", [self.db, self.uid, ODOO_PASSWORD, model, method, list(args)])

    def module_state(self, name):
        modules = self.execute("ir.module.module", "search_read", [["name", "=", name]], ["state"])
        return modules[0]["state"] if modules else None

    def install_module(self, name):
        self.execute("ir.module.module", "button_immediate_install", [self.execute("ir.module.module", "search", [["name", "=", name]])])

    def set_param(self, key, value):
        self.execute("ir.config_parameter", "set_param", key, value)


def odoo_setup(odoo, subject):
    """Link the Odoo demo user to the Keycloak subject and configure auth.oauth.provider."""
    # The token is issued for KEYCLOAK_URL, but Odoo downloads the keys in-container.
    odoo.set_param("auth_keycloak_session.issuer", f"{KEYCLOAK_URL}/realms/{REALM}")
    odoo.set_param(
        "auth_keycloak_session.jwks_url", f"{ODOO_KEYCLOAK_URL}/realms/{REALM}/protocol/openid-connect/certs"
    )
    odoo.set_param("auth_keycloak_session.audience", APP_CLIENT)
    odoo.set_param("auth_oauth.authorization_header", "True")

    users = odoo.execute("res.users", "search_read", [["login", "=", DEMO_LOGIN]], ["login"])
    if not users:
        raise RuntimeError(f"Odoo user {DEMO_LOGIN} does not exist.")
    odoo.execute("res.users", "write", [users[0]["id"]], {"oauth_uid": subject})

    providers = odoo.execute(
        "auth.oauth.provider", "search_read", [["client_id", "=", APP_CLIENT]], ["id", "client_id"]
    )
    values = {
        "name": "Keycloak",
        "client_id": APP_CLIENT,
        "auth_endpoint": f"{KEYCLOAK_URL}/realms/{REALM}/protocol/openid-connect/auth",
        "scope": "openid profile email",
        "validation_endpoint": f"{KEYCLOAK_URL}/realms/{REALM}/protocol/openid-connect/userinfo",
        "data_endpoint": f"{KEYCLOAK_URL}/realms/{REALM}/protocol/openid-connect/userinfo",
        "enabled": True,
        "body": json.dumps({"en_US": "Log in with Keycloak"}),
        "css_class": "fa fa-fw fa-key",
    }
    if providers:
        odoo.execute("auth.oauth.provider", "write", [providers[0]["id"]], values)
    else:
        odoo.execute("auth.oauth.provider", "create", values)
    return users[0]


# --- orchestration ---------------------------------------------------------


def ensure_server_wide_module(verbose=print):
    """Serve the exchange route without a database.

    Odoo only answers database-less requests from server-wide modules. The
    route must be reachable before a session exists, so the module is added to
    SERVER_WIDE_MODULES in the Odoo project and the compose file is re-rendered.
    """
    import subprocess

    env_file = os.path.join(ODOO_PROJECT, ".env")
    if not os.path.isfile(env_file):
        verbose(f"Odoo project {ODOO_PROJECT} has no .env, skipping server-wide module.")
        return False

    with open(env_file, encoding="utf-8") as handle:
        lines = handle.read().splitlines()

    current = ""
    for line in lines:
        if line.startswith("SERVER_WIDE_MODULES="):
            current = line.split("=", 1)[1].strip()
            break

    modules = [module for module in current.split(",") if module] or ["base", "web"]
    if SERVER_WIDE_MODULE in modules:
        return False
    modules.append(SERVER_WIDE_MODULE)

    lines = [line for line in lines if not line.startswith("SERVER_WIDE_MODULES=")]
    lines.append(f"SERVER_WIDE_MODULES={','.join(modules)}")
    with open(env_file, "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines) + "\n")

    subprocess.run(["./task", "template-compose"], cwd=ODOO_PROJECT, check=True, capture_output=True)
    subprocess.run(
        ["docker", "compose", "up", "-d", "--force-recreate", "odoo"],
        cwd=ODOO_PROJECT,
        check=True,
        capture_output=True,
    )
    verbose(f"Added {SERVER_WIDE_MODULE} to SERVER_WIDE_MODULES and recreated the Odoo container.")
    return True


def keycloak_reachable_from_odoo():
    """Check that the Odoo container resolves the in-network Keycloak address."""
    import subprocess

    probe = (
        "curl -sf -o /dev/null -w '%{http_code}' "
        f"{ODOO_KEYCLOAK_URL}/realms/{REALM}/.well-known/openid-configuration"
    )
    result = subprocess.run(["docker", "exec", "odoo", "sh", "-c", probe], capture_output=True, text=True)
    return result.stdout.strip() == "200"


def write_app_secrets(client_secret):
    """Add the app credentials to the project .env without touching other keys."""
    values = {
        "KEYCLOAK_URL": KEYCLOAK_URL,
        "KEYCLOAK_REALM": REALM,
        "APP_CLIENT_ID": APP_CLIENT,
        "APP_CLIENT_SECRET": client_secret,
        "APP_URL": "http://localhost:3000",
        "ODOO_URL": ODOO_URL,
        "ODOO_DB": ODOO_DB,
        "APP_COOKIE_SECRET": secrets.token_hex(32),
    }

    lines = []
    if os.path.isfile(APP_ENV):
        with open(APP_ENV, encoding="utf-8") as handle:
            lines = handle.read().splitlines()

    # Keep the existing cookie secret so sessions survive a re-run.
    for line in lines:
        key, separator, value = line.partition("=")
        if separator and key.strip() == "APP_COOKIE_SECRET" and value.strip():
            values["APP_COOKIE_SECRET"] = value.strip()

    lines = [line for line in lines if line.partition("=")[0].strip() not in values]
    lines.extend(f"{key}={value}" for key, value in values.items())

    with open(APP_ENV, "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines) + "\n")
    return APP_ENV


def setup(verbose=print):
    """Run the full setup and return a summary of the created resources."""
    keycloak = Keycloak()
    keycloak.admin_token()
    verbose("Authenticated with the Keycloak admin API.")

    if keycloak.ensure_realm():
        verbose(f"Created realm {REALM}.")
    verbose(f"Realm {REALM} is ready.")

    if keycloak.ensure_user_profile():
        verbose("Added login attribute to the user profile.")
    user_id, created = keycloak.ensure_user()
    keycloak.set_password(user_id)
    verbose(f"{'Created' if created else 'Found'} user {DEMO_LOGIN} (id {user_id}).")

    if keycloak.ensure_role():
        verbose(f"Created realm role {ROLE}.")
    keycloak.assign_role(user_id)
    verbose(f"Assigned role {ROLE} to {DEMO_LOGIN}.")

    app_uuid, app_secret = keycloak.ensure_client(app_client_payload())
    keycloak.protocol_mapper(app_uuid, "login", demo_attribute_mapper())
    keycloak.ensure_client(odoo_client_payload())
    verbose(f"Configured clients {APP_CLIENT} and {ODOO_CLIENT}.")

    odoo = Odoo()
    if ensure_server_wide_module(verbose):
        odoo = Odoo()
    if odoo.module_state("auth_keycloak_session") != "installed":
        odoo.install_module("auth_keycloak_session")
        verbose("Installed Odoo module auth_keycloak_session.")
    if not keycloak_reachable_from_odoo():
        verbose(
            "Odoo cannot reach Keycloak. Start the containers with './task start' and "
            f"'task start odoo' in {ODOO_PROJECT}, they share the Keycloak network."
        )
    odoo_user = odoo_setup(odoo, user_id)
    verbose(f"Linked Odoo user {odoo_user['login']} to Keycloak subject {user_id}.")
    verbose(f"Wrote app secrets to {write_app_secrets(app_secret)}.")

    return {
        "realm": REALM,
        "user": f"{DEMO_LOGIN}:{DEMO_LOGIN}",
        "app_client": APP_CLIENT,
        "odoo_client": ODOO_CLIENT,
        "role": ROLE,
    }

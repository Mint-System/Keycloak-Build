---
commit_ref: 21234fb2cfde3881e0ef363ca21c15d9b19215c2
title: "Create app with Keycloak login and Odoo data"
author: "Janik von Rotz <login@janikvonrotz.ch>"
session_id: 01a25ee0-de2c-74c6-86a8-2c18b5cb66f6
action: execute
state: completed
date_completed: 2026-12-10
harness: Pi
provider: mistral
model: deepseek-v4-1-flash-1017
sandbox: none
input_tokens: 494413
output_tokens: 125433
---

# Create app with Keycloak login and Odoo data

Note: @Clanker refers to the "ai agent" (you) who is working on this prompt file.

@Clanker when working on this prompt file, make sure to:

- Read the `AGENTS.md` to get an understanding of the project
- Read task section and prepare a list of todos
- Update the todo list while working on task

@Clanker When task is completed set frontmatter state to review. If you have access to session info add token count and session id. Prompt the author to verify the results.

## Task

I want you to create a simple web app that allows logging in with Keycloak and then reads data from Odoo.

### Odoo

I have started a local Odoo container `[main][~/Odoo-Build]$ task start odoo`.

Use `admin:admin` to log into <http://localhost:8069/odoo>

And initalized an empty database `[main][~/Odoo-Build]$ task exec odoo init-db`

Then I have installed the `auth_oauth_login_field` module.

### Keycloak

I have stared a local Keycloak container `main][~/Keycloak-Build]$ task start`.

Use `admin:admin` to log into <http://localhost:8080/admin/>

### Setup realm

Create a Keycloak realm "OCAD" with the user `demo` (renamed to `Customer`).

### Init app

Create simple app with <https://htmx.org/> in `./app`.

The app shows a login button and page with data from Odoo.

Clicking on the button initates an OAuth2 / Open ID Connect flow with Keycloak.

The app must be available at <http://localhost:3000>.

Setup the Keycloak client and secrets for the app.

### Read data from Odoo

The goal of the app is that it can read data from Odoo using the token received from Keycloak.

I think the JWT token needs to be validated by Odoo and bridged into an Odoo session for the `demo` user.

If necessary create an Odoo module in `~/Odoo-Build/addons/server_tools` with the `~/Odoo-Build/task create-module` command.

### Setup demo

In order to configure Keycloak and Odoo I want you to create Jupyter notebook `proc/setup_keycloak_odoo_demo.ipynb`.

The notebooks checks if Odoo and Keycloak are running. It then sets up the realm, client and oauth configuration.

Everything necessary for the app to make the connection.

### Start app

Add a command `task start-app` that launches the app and uses `open-url` to open the browser / app url.

### Env

### Testing

I will test the login flow with the `demo` user and check if the user data is read from Odoo.

### Docs

Create `docs/guides/demo-app.md` that showcases the app and the login workflow. It refers to https://odoo.build/ for the Odoo container. 

## Worklog

### Summary

Built the htmx app in `app/server.py` with the Keycloak authorization code flow and PKCE, a signed cookie session and an Odoo JSON-RPC client. It lists the Odoo companies on <http://localhost:3000>.

Added the Odoo module `~/Odoo-Build/addons/server_auth/auth_keycloak_session`. It validates the Keycloak access token against the JWKS (RS256, `iss`, `exp`, `aud`/`azp`), matches the `sub` to the Odoo user and returns a `session_id` cookie. The route `POST /keycloak/session` is used by the app.

Added `proc/setup_demo.py` and the notebook `proc/setup_keycloak_odoo_demo.ipynb`. They provision the realm `Customer`, the user `demo` / `demo`, the clients `ocad-app` and `ocad-odoo`, the OAuth provider and the link to the Odoo user. Both are idempotent.

Added the task commands `init-app`, `setup-demo`, `start-app` and `stop-app`. `setup-demo` runs the notebook with papermill.

### Findings

- Odoo resolves the database from the session cookie. The exchange happens before a session exists, so the request must be served without a database. Odoo only serves those requests from server-wide modules, therefore `auth_keycloak_session` is added to `SERVER_WIDE_MODULES` and the container is re-created. The setup does this.
- Keycloak publishes on `127.0.0.1`, so Keycloak joins the Odoo Docker network `odoo-build_default` and Odoo fetches the JWKS from `http://keycloak:8080`. The network is declared external, so Odoo must start first. The token issuer stays `http://localhost:8080`.
- The legacy `/jsonrpc` endpoint is gone in Odoo 18. The app uses `/web/dataset/call_kw`.
- The app styling mirrors the Zensical theme of the docs. Font sizes inherit from the body.

### Verification

`tmp/browser_sim.py` drives the full flow: login, callback, 9 partners read from Odoo, logout. The run was repeated from scratch (containers removed, database initialized, module installed, realm created). The notebook runs clean with papermill and the docs build with Zensical.

Confirmed by the author.

@Clanker If author confirms results set frontmatter state to completed, otherwise to aborted. Update date, harness, sandbox, provider and model. If you have access to session info update token count. Finally, update the changelog with the most important changes.

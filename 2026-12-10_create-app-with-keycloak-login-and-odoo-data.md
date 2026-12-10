---
commit_ref:
title: "Create app with Keycloak login and Odoo data"
author: "Janik von Rotz <login@janikvonrotz.ch>"
session_id:
action: execute
state: draft
date_completed: YYYY-MM-DD
harness:
provider:
model:
sandbox:
input_tokens:
output_tokens:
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

Create a Keycloak realm "OCAD" with the user `demo`.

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

### Testing

I will test the login flow with the `demo` user and check if the user data is read from Odoo.

## Worklog

@Clanker Add a summary here once the task has been completed.

@Clanker If author confirms results set frontmatter state to completed, otherwise to aborted. Update date, harness, sandbox, provider and model. If you have access to session info update token count. Finally, update the changelog with the most important changes.

---
commit_ref:
title: "Sync Odoo and Keycloak user updates"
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

# Sync Odoo and Keycloak user updates

Note: @Clanker refers to the "ai agent" (you) who is working on this prompt file.

@Clanker when working on this prompt file, make sure to:

- Read the `AGENTS.md` to get an understanding of the project
- Read task section and prepare a list of todos
- Update the todo list while working on task

@Clanker When task is completed set frontmatter state to review. If you have access to session info add token count and session id. Prompt the author to verify the results.

## Task

With the last prompt `tmp/prompt-log/2026-12-10_create-app-with-keycloak-login-and-odoo-data.md` I got an app that allows logging in with Keycloak and then retrieves data from Odoo.

The `demo` user can access the Keycloak account profile on <http://localhost:8080/realms/Customer/account> and change his mail address, firstname or lastname. I want to sync this information from Keycloak to Odoo.

If the `name` or `email` changes in Odoo, I want to sync this property with keycloak.

Syncing both ways requires an Odoo service user in Keycloak and Keycloak service user in Odoo. I want to explore how this sync can be achieved.

### Research

First I want you to make a research how this problem can be solved.

My idea would be the following:

Create a module `keycloak_base` in the `~/Odoo-Build/addons/connector` repo. This module does two things.
First it exposes a webhook route that can be called by Keycloak. Second it can call the Keycloak REST API and make updates.
The module depends on `partner_firstname`.
For Keycloak the <https://gitlab.com/mrbuch/keycloak/keycloak-client-webhook> extension makes the webhook call to Odoo.
Odoo gets a Keycloak user that can access the Kecyloak REST API.

The `setup-demo` command makes the necessary configuration.

### Implement

If we have validated the strategy for this sync, proceed with the implementation.

### Testing

I will do manual testing when everything is ready.

- Log into app with `demo@example.com`
- Open Keycloak account page
- Change mail address to `demo@example.org`
- Go back to app and check if updated data from Odoo is shown

- Log into Odoo as `admin`
- Open the `res.partner` entry for `demo` user
- Change the `firstname`
- Log into Keycloak as `admin`
- Check if firstname of demo user has been updated

## Worklog

@Clanker Add a summary here once the task has been completed.

@Clanker If author confirms results set frontmatter state to completed, otherwise to aborted. Update date, harness, sandbox, provider and model. If you have access to session info update token count. Finally, update the changelog with the most important changes.

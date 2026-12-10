# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

### Added

- Add Docker Compose setup with Keycloak and Postgres containers
- Add `start`, `stop` and `remove` task commands
- Add Zensical documentation build with Material theme, Mint System nav button and Plausible analytics
- Add Keycloak logo, Matrix badge and README
- Add htmx demo app in `app/` with Keycloak OIDC login (authorization code + PKCE) and Odoo data via JSON-RPC
- Add Odoo module `auth_keycloak_session` that validates Keycloak JWTs against the JWKS and exchanges them for an Odoo session
- Add `proc/setup_keycloak_odoo_demo.ipynb` and `proc/setup_demo.py` to provision the realm `Customer`, the user `demo` and the OIDC clients
- Add `init-app`, `setup-demo`, `start-app` and `stop-app` task commands
- Add configurable `CONTAINER_NETWORK`, Keycloak joins the Odoo Docker network

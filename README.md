![](./logo.png)

Keycloak Build
===

[![matrix-badge](https://matrix.to/img/matrix-badge.svg)](https://matrix.to/#/#keycloak-build:mint-system.ch)

This is the [Mint System](https://www.mint-system.ch/) Keycloak development environment.

This projects provides a highly opinionated way to run Keycloak locally.

## Requirements

The Keycloak development environment has the following requirements:

- [Docker](https://docs.docker.com/engine/install/) and [Docker Compose](https://docs.docker.com/compose/)
- [uv](https://docs.astral.sh/uv/) for the documentation build
- bash/zsh alias `task='./task'` with optional [completion](https://taskfile.build/usage/#completion)

## Usage

Clone this repository.

```bash
git clone git@github.com:Mint-System/Keycloak-Build.git
cd Keycloak-Build
```

Copy the environment file.

```bash
cp .env.template .env
```

**Start Keycloak**

Run docker compose. Keycloak is available at <http://localhost:8080> with user `admin` and password `admin`.

```bash
task start
```

**Stop Keycloak**

Stop the containers and preserve the data.

```bash
task stop
```

**Remove Keycloak**

Remove the containers and the Postgres volume.

```bash
task remove
```

**Odoo SSO demo**

The `app` folder contains an htmx app that logs in via Keycloak and reads data from Odoo (requires the Odoo project in `~/Odoo-Build`).

```bash
./task init-app
task start-app
```

Open <http://localhost:3000> and log in with `demo` / `demo`.

See `task help` or [docs/usage.md](./docs/usage.md) for details about the project commands.

## Documentation

Initialize the documentation build dependencies:

```bash
task init-zensical-docs
```

Run the documentation development server:

```bash
task dev-zensical-docs
```

Build the documentation website:

```bash
task build-zensical-docs
```

Serve the built documentation:

```bash
task serve-zensical-docs
```

## License

[AGPL-3.0-only](LICENSE)

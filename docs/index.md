Keycloak Build
===

[![matrix-badge](https://matrix.to/img/matrix-badge.svg)](https://matrix.to/#/#keycloak-build:mint-system.ch)

The [Mint System](https://www.mint-system.ch/) Keycloak development environment.

This project provides a highly opinionated way to run Keycloak locally.

- 🐳 **Container Compose**: Spin up a Keycloak and Postgres container with one command.
- 🔑 **Admin Access**: Log in with a preconfigured bootstrap admin.
- 📦 **Realm Import**: Declare realms in the `realm` folder and import them on startup.
- 💻 **Keycloak CLI**: Run `kcadm.sh` and `kc.sh` commands inside the container.

## Usage

Clone this repository.

```bash
git clone git@github.com:Mint-System/Keycloak-Build.git
cd Keycloak-Build
```

Start and initialize Keycloak.

```bash
task start
```

Open <http://localhost:8080> and log in with `admin` / `admin`.

Stop the containers.

```bash
task stop
```

Remove the containers and the Postgres volume.

```bash
task remove
```

See [Usage](usage.md) for details.

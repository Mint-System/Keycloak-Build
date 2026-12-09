Usage
===

The usage section is a set of workflows. See `task help` for details about the project commands.

## Docker

Start Keycloak and Postgres. The admin user is created on the first start.

```bash
task start
```

Open <http://localhost:8080> and log in with the user `admin` and the password `admin`.

Start only the Postgres container.

```bash
task start postgres
```

Connect to `postgres://localhost:5433`.

Stop all containers. The data is preserved.

```bash
task stop
```

Stop a single container.

```bash
task stop keycloak
```

Remove all containers and the Postgres volume.

```bash
task remove
```

Remove a single container and its volume.

```bash
task remove keycloak
```

## Configuration

The container configuration is set in the `.env` file.

| Variable                  | Default                            | Description                    |
|---------------------------|------------------------------------|--------------------------------|
| `KEYCLOAK_IMAGE`          | `quay.io/keycloak/keycloak:26.4.7` | Keycloak container image.      |
| `KEYCLOAK_ADMIN_USER`     | `admin`                            | Bootstrap admin user name.     |
| `KEYCLOAK_ADMIN_PASSWORD` | `admin`                            | Bootstrap admin password.      |
| `POSTGRES_USER`           | `keycloak`                         | Postgres user and database.    |
| `POSTGRES_PASSWORD`       | `keycloak`                         | Postgres password.             |

## Realm Import

Keycloak imports all realm files in the `realm` folder on startup. Export a realm file with:

```bash
docker exec -it keycloak /opt/keycloak/bin/kc.sh export --dir /tmp/export --realm myrealm
docker cp keycloak:/tmp/export/myrealm-realm.json ./realm/
```

Restart Keycloak to apply the import.

```bash
task stop keycloak
task start keycloak
```

## Administration CLI

Configure and use `kcadm.sh` inside the container.

```bash
docker exec -it keycloak /opt/keycloak/bin/kcadm.sh config credentials \
  --server http://localhost:8080 --realm master \
  --user admin --password admin
docker exec -it keycloak /opt/keycloak/bin/kcadm.sh get realms
```

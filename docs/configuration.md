# Configuration

This page describes all settings of the Steam Player Count Tracker in one place.
The other documents link here instead of repeating the settings.

## Table of Contents

- [Configuration](#configuration)
  - [Table of Contents](#table-of-contents)
  - [Overview](#overview)
  - [Backend Environment Variables (`backend/.env`)](#backend-environment-variables-backendenv)
  - [Backend Settings (`backend/config.toml`)](#backend-settings-backendconfigtoml)
  - [Frontend Settings (`frontend/config.toml`)](#frontend-settings-frontendconfigtoml)
  - [Applying Changes](#applying-changes)

---

## Overview

| File | In Git | Content |
| --- | --- | --- |
| `backend/.env` | No (secret) | Database login, host and port of the backend API |
| `backend/.env.example` | Yes | Template for `backend/.env` |
| `backend/config.toml` | Yes | Collection interval and default games |
| `frontend/config.toml` | Yes | Port of the dashboard and address of the backend |

---

## Backend Environment Variables (`backend/.env`)

Create the file from the template and set a password:

```sh
cp backend/.env.example backend/.env
nano backend/.env
```

```env
POSTGRES_USER="postgres"
POSTGRES_PASSWORD="choose-a-password"

APP_HOST="0.0.0.0"
APP_PORT="8000"
```

| Variable | Required | Default | Meaning |
| --- | --- | --- | --- |
| `POSTGRES_USER` | Yes | `postgres` (template) | Name of the database user |
| `POSTGRES_PASSWORD` | Yes | – | Password of the database user. The backend does not start without it. |
| `APP_HOST` | No | `0.0.0.0` | Address the backend API listens on. |
| `APP_PORT` | No | `8000` | Port of the backend API. Also used for the port mapping in Docker Compose. |

Docker Compose builds the connection string for the backend from these values:

```text
DATABASE_URL = postgresql://POSTGRES_USER:POSTGRES_PASSWORD@db:5432/mydb
```

> [!IMPORTANT]
> Use only letters and digits in the password. Characters like `@`, `:`, `/`, `#`, `?` or `%`
> break the `DATABASE_URL` and the backend cannot connect to the database.
> `backend/.env` is ignored by Git and must never be committed.

The database saves the user and password the first time it starts. If you change `POSTGRES_PASSWORD`
later, the `db-password-sync` helper updates the stored password to match `.env` on the next start,
so your data is preserved and the backend connects with the new password. Setting the same password
again is a harmless no-op. Changing `POSTGRES_USER` is **not** handled by the helper; if you change
the user you must start over, which deletes all collected data:
`docker compose -f ./backend/docker-compose.yaml down -v`.

**Checks at startup:** If `DATABASE_URL`, `APP_HOST` or `APP_PORT` is missing, or the password is empty,
the backend logs an error and stops with exit code `1`. The Makefile targets that start the database
also check that `backend/.env` exists.

---

## Backend Settings (`backend/config.toml`)

```toml
update_interval = 120
sync_target = 60
safety_delay = 15

[games]
init_default_list = true
default_game_id_list = [
    730,      # Counter-Strike 2
    526870,   # Satisfactory
]
```

| Setting | Type | Default | Meaning |
| --- | --- | --- | --- |
| `update_interval` | int, > 0 | `120` | Seconds between two collection rounds |
| `sync_target` | int, > 0 | `60` | Starts the rounds on a time grid, e.g. `60` = at full minutes, `300` = every 5 minutes |
| `safety_delay` | int, > 0 | `15` | Minimum wait in seconds after each round |
| `games.init_default_list` | bool | `true` | Adds the default games at startup |
| `games.default_game_id_list` | list of int | 17 games | Steam app IDs of the default games |

The Steam app ID is the number in the Steam store link of a game, e.g. `730` for Counter-Strike 2.
Default games that are already stored or unknown on Steam are skipped.

**Checks at startup:** If `config.toml` is missing or not valid TOML, or if `update_interval`, `sync_target`
or `safety_delay` is missing, not an integer (e.g. `"120"` or `60.5`) or not greater than `0`, the backend
logs an error and stops with exit code `1`.

---

## Frontend Settings (`frontend/config.toml`)

```toml
[backend]
url = "http://localhost:8000"
timeout = 5.0

[server]
port = 8080
debug = false
```

| Setting | Type | Default | Meaning |
| --- | --- | --- | --- |
| `backend.url` | string | `http://localhost:8000` | Address of the backend API |
| `backend.timeout` | float | `5.0` | Seconds to wait for an answer from the backend |
| `server.port` | int | `8080` | Port of the dashboard. If changed, also change `ports` in `frontend/docker-compose.yaml`. |
| `server.debug` | bool | `false` | Flask debug mode. Keep `false` outside of development. |

**`BACKEND_URL` environment variable:** If it is set, it overrides `backend.url`. In Docker, the frontend
uses `http://host.docker.internal:8000`, so it reaches the backend through the port that the backend
publishes on the host. If you change `APP_PORT` in `backend/.env`, change the port in `BACKEND_URL` too.

---

## Applying Changes

| Changed file | Command |
| --- | --- |
| `backend/.env` or `backend/config.toml` | `make backend-down`, then `make backend-up` |
| `frontend/config.toml` | `make frontend-down`, then `make frontend-up` |

Changes to `POSTGRES_PASSWORD` in `backend/.env` are applied automatically on the next start: the
`db-password-sync` helper updates the stored password while preserving all collected data.

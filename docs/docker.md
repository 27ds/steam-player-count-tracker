# Docker Setup

This project uses Docker and Docker Compose to provide consistent environments
for production, local development, and CI/CD pipelines. All build targets are
defined in a single multi-stage `Dockerfile` (`base`, `ci`, `runtime`, and `dev`).

## Table of Contents

- [Docker Setup](#docker-setup)
  - [Table of Contents](#table-of-contents)
  - [Prerequisites \& Environment Variables](#prerequisites--environment-variables)
  - [Architecture \& Startup Flow](#architecture--startup-flow)
  - [Building \& Running Containers](#building--running-containers)
    - [Using the Makefile (Recommended)](#using-the-makefile-recommended)
    - [Using Docker Compose Directly](#using-docker-compose-directly)
  - [Container Targets](#container-targets)
    - [`runtime` (Production)](#runtime-production)
    - [`dev` (Local Development)](#dev-local-development)
    - [`ci` (CI/CD)](#ci-cicd)
  - [CI/CD Pipeline](#cicd-pipeline)

---

## Prerequisites & Environment Variables

Before building or starting the containers, ensure you have the following installed:

- **Docker** (with **Docker Buildx** enabled for Compose overrides/patching)
- **Docker Compose** (v2+)
- **Make** (optional, for using the shortcut commands in the root `Makefile`)

Create `backend/.env` from the template and set `POSTGRES_PASSWORD`:

```sh
cp backend/.env.example backend/.env
```

The backend refuses to start without a password. The Makefile targets `backend-up`, `backend-run` and
`backend-shell` check that `backend/.env` exists and abort with a hint if it is missing.

> **Changing the password later:** PostgreSQL only applies `POSTGRES_PASSWORD` when the data
> volume is initialized on the very first start. On every later start the password stored in the
> volume wins, so editing `POSTGRES_PASSWORD` in `backend/.env` alone would make the app fail to
> authenticate. To keep the volume password in sync with `.env`, the stack runs a one-shot
> `db-password-sync` helper before the app starts (see [Architecture & Startup Flow](#architecture--startup-flow)).
> Your data is preserved; only the stored password is updated to match `.env`.

All variables and their defaults are described in [Configuration](configuration.md).

---

## Architecture & Startup Flow

The Compose stack consists of three services:

| Service | Image / Target | Description |
| :--- | :--- | :--- |
| **`app`** | `Dockerfile` (`runtime` / `dev`) | Runs the Python application (`python src/main.py`) and connects to the database via `DATABASE_URL`. |
| **`db`** | `postgres:18` | PostgreSQL database with persistent storage (`db_data` volume) and a `pg_isready` healthcheck. |
| **`db-password-sync`** | `postgres:18` | One-shot helper that aligns the password stored in the `db_data` volume with `POSTGRES_PASSWORD` from `.env`. It shares the `db` network namespace, so it connects over the trusted `127.0.0.1` route without needing the old password. |

The `app` service uses `depends_on` to wait for both the database to become healthy and the
`db-password-sync` helper to finish (`service_completed_successfully`), so the app never starts
before the stored password matches `.env`:

```mermaid
flowchart TD
    start([Start]) --> db[Start db container]
    db --> health{DB healthcheck passed?}
    health -- No --> health
    health -- Yes --> sync[Run db-password-sync: set volume password from .env]
    sync --> app[Start app container: python src/main.py]
```

---

## Building & Running Containers

All build stages live in a single `Dockerfile`. To apply the development overrides
(`docker-compose.dev.yaml`) on top of the base configuration (`docker-compose.yaml`),
Docker Buildx is required.

### Using the Makefile (Recommended)

Shortcut targets are provided in the root `Makefile`:

- **Build development container:**

  ```sh
  make backend-build-dev
  ```

- **Start stack (prebuilt image):**

  ```sh
  make backend-up
  ```

- **Run the full stack (recommended):** verifies the environment file, pulls
  the latest images, and starts the stack:

  ```sh
  make backend-run
  ```

- **Start stack:**

  ```sh
  make backend-up-dev
  ```

- **Open a shell in the development container**

  ```sh
  make backend-shell
  ```

- **Pull images:** downloads the latest base images (services that are built
  locally are skipped):

  ```sh
  make backend-pull
  ```

- **Stop stack:**

  ```sh
  make backend-down
  ```

### Using Docker Compose Directly

- **Start the development stack** (patches `docker-compose.yaml` with `docker-compose.dev.yaml` to use the `dev` target):

  ```sh
  cd backend && docker compose -f docker-compose.yaml -f docker-compose.dev.yaml up --build
  ```

- **Start the runtime stack:**

  ```sh
  cd backend && docker compose up -d
  ```

- **Stop all containers:**

  ```sh
  cd backend && docker compose down
  ```

---

## Container Targets

### `runtime` (Production)

- **Base:** `python:3.14-slim` (via `base`)
- **Purpose:** Lightweight image containing only the system dependencies (`build-essential`)
and Python packages required to run the application in production.

### `dev` (Local Development)

- **Base:** `runtime`
- **Purpose:** Extends the `runtime` image by installing development dependencies
in editable mode (`pip install -e ".[dev]"`). Combined with the `.:/app` volume mount,
code changes on the host are immediately reflected inside the container.

### `ci` (CI/CD)

- **Base:** `base` (`python:3.14-slim`)
- **Purpose:** Designed strictly for automated CI/CD pipelines rather than local
execution. It installs `.[dev]` dependencies without the full runtime build tools
to keep pipeline runs fast.

---

## CI/CD Pipeline

The `ci` target is used in automated workflows to enforce code quality and run tests:

- **Formatting:** `ruff format --check`
- **Linting:** `ruff check`
- **Type Checking:** `pyrefly`
- **Unit Tests:** `python -m unittest`

To test the CI image locally:

```bash
docker build --target ci -t app-ci .
docker run --rm app-ci ruff check
```

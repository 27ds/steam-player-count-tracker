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

Create a `.env` file in the backend root based on `.env.example`:

```sh
cp backend/.env.example backend/.env
```

Configure the required database credentials in `backend/.env`:

```env
POSTGRES_USER="postgres"
POSTGRES_PASSWORD=""
```

Set `POSTGRES_PASSWORD` to a strong password of your choice. The backend refuses to start without a password.

Optionally, the host and port of the backend can be changed (defaults shown):

```env
APP_HOST="0.0.0.0"
APP_PORT="8000"
```

The Makefile targets `backend-up` and `backend-run` verify that `backend/.env`
exists and abort with a hint if it is missing.

---

## Architecture & Startup Flow

The Compose stack consists of two main services:

| Service | Image / Target | Description |
| :--- | :--- | :--- |
| **`app`** | `Dockerfile` (`runtime` / `dev`) | Runs the Python application (`python src/main.py`) and connects to the database via `DATABASE_URL`. |
| **`db`** | `postgres:18` | PostgreSQL database with persistent storage (`db_data` volume) and a `pg_isready` healthcheck. |

The `app` service uses `depends_on` with `condition: service_healthy` to ensure
the database is ready to accept connections before `src/main.py` starts:

```mermaid
flowchart TD
    start([Start]) --> db[Start db container]
    db --> health{DB healthcheck passed?}
    health -- No --> health
    health -- Yes --> app[Start app container: python src/main.py]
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

.PHONY: backend-check-env backend-up backend-pull backend-run backend-down backend-update backend-build-dev backend-up-dev backend-shell backend-format backend-lint backend-typecheck backend-unittest-steam_client backend-unittest-db_client backend-unittest-api backend-unittest-main backend-check backend-unittest frontend-up frontend-down frontend-update frontend-build-dev frontend-up-dev frontend-shell frontend-format frontend-lint frontend-typecheck frontend-unittest-api_client frontend-unittest-web frontend-check frontend-unittest doku-build doku-lint doku-spellchecking doku-check

# ===============================================================
# BACKEND
# ===============================================================
backend-check-env:
ifeq ($(wildcard backend/.env),)
	$(info Error: Environment file backend/.env not found!)
	$(info Create it from the example file and set your database credentials:)
	$(info - Linux/macOS: cp backend/.env.example backend/.env)
	$(info - Windows:     copy backend\.env.example backend\.env)
	$(info See README.md and docs/docker.md for more information.)
	$(error Missing backend/.env)
endif

# --- run released image (pulled from ghcr.io) ---
backend-up: backend-check-env
	docker compose -f ./backend/docker-compose.yaml up -d

backend-pull:
	docker compose -f ./backend/docker-compose.yaml pull --ignore-buildable

backend-run: backend-check-env backend-pull backend-up

backend-down:
	docker compose -f ./backend/docker-compose.yaml down

backend-update:
	docker compose -f ./backend/docker-compose.yaml pull

# --- development (local code, dev image) ---
backend-build-dev:
	docker compose -f ./backend/docker-compose.yaml -f ./backend/docker-compose.dev.yaml build

backend-up-dev:
	docker compose -f ./backend/docker-compose.yaml -f ./backend/docker-compose.dev.yaml up -d

backend-shell: backend-check-env
	docker compose -f ./backend/docker-compose.yaml -f ./backend/docker-compose.dev.yaml run --rm app bash

backend-format:
	docker compose -f ./backend/docker-compose.yaml -f ./backend/docker-compose.dev.yaml run --rm --no-deps app ruff format src
	docker compose -f ./backend/docker-compose.yaml -f ./backend/docker-compose.dev.yaml run --rm --no-deps app ruff format tests

backend-lint:
	docker compose -f ./backend/docker-compose.yaml -f ./backend/docker-compose.dev.yaml run --rm --no-deps app ruff check src --fix
	docker compose -f ./backend/docker-compose.yaml -f ./backend/docker-compose.dev.yaml run --rm --no-deps app ruff check tests --fix

backend-typecheck:
	docker compose -f ./backend/docker-compose.yaml -f ./backend/docker-compose.dev.yaml run --rm --no-deps app pyrefly check src
	docker compose -f ./backend/docker-compose.yaml -f ./backend/docker-compose.dev.yaml run --rm --no-deps app pyrefly check tests

backend-unittest-steam_client:
	docker compose -f ./backend/docker-compose.yaml -f ./backend/docker-compose.dev.yaml run --rm --no-deps app python -m unittest tests.test_steam_client -v

backend-unittest-db_client:
	docker compose -f ./backend/docker-compose.yaml -f ./backend/docker-compose.dev.yaml run --rm --no-deps app python -m unittest tests.test_db_client -v

backend-unittest-api:
	docker compose -f ./backend/docker-compose.yaml -f ./backend/docker-compose.dev.yaml run --rm --no-deps app python -m unittest tests.test_api -v

backend-unittest-main:
	docker compose -f ./backend/docker-compose.yaml -f ./backend/docker-compose.dev.yaml run --rm --no-deps -e PYTHONPATH=src app python -m unittest tests.test_main -v

backend-check: backend-format backend-lint backend-typecheck

backend-unittest: backend-unittest-steam_client backend-unittest-db_client backend-unittest-api backend-unittest-main

# ===============================================================
# FRONTEND
# ===============================================================
# --- run released image (pulled from ghcr.io) ---
frontend-up:
	docker compose -f ./frontend/docker-compose.yaml up -d

frontend-down:
	docker compose -f ./frontend/docker-compose.yaml down

frontend-update:
	docker compose -f ./frontend/docker-compose.yaml pull

# --- development (local code, dev image) ---
frontend-build-dev:
	docker compose -f ./frontend/docker-compose.yaml -f ./frontend/docker-compose.dev.yaml build

frontend-up-dev:
	docker compose -f ./frontend/docker-compose.yaml -f ./frontend/docker-compose.dev.yaml up -d

frontend-shell:
	docker compose -f ./frontend/docker-compose.yaml -f ./frontend/docker-compose.dev.yaml run --rm app bash

frontend-format:
	docker compose -f ./frontend/docker-compose.yaml -f ./frontend/docker-compose.dev.yaml run --rm --no-deps app ruff format src
	docker compose -f ./frontend/docker-compose.yaml -f ./frontend/docker-compose.dev.yaml run --rm --no-deps app ruff format tests

# EXE002: Windows bind mounts show every file as executable inside docker
frontend-lint:
	docker compose -f ./frontend/docker-compose.yaml -f ./frontend/docker-compose.dev.yaml run --rm --no-deps app ruff check src --fix --extend-ignore EXE002
	docker compose -f ./frontend/docker-compose.yaml -f ./frontend/docker-compose.dev.yaml run --rm --no-deps app ruff check tests --fix --extend-ignore EXE002

frontend-typecheck:
	docker compose -f ./frontend/docker-compose.yaml -f ./frontend/docker-compose.dev.yaml run --rm --no-deps app pyrefly check src
	docker compose -f ./frontend/docker-compose.yaml -f ./frontend/docker-compose.dev.yaml run --rm --no-deps app pyrefly check tests

frontend-unittest-api_client:
	docker compose -f ./frontend/docker-compose.yaml -f ./frontend/docker-compose.dev.yaml run --rm --no-deps app python -m unittest tests.test_api_client -v

frontend-unittest-web:
	docker compose -f ./frontend/docker-compose.yaml -f ./frontend/docker-compose.dev.yaml run --rm --no-deps app python -m unittest tests.test_web -v

frontend-check: frontend-format frontend-lint frontend-typecheck

frontend-unittest: frontend-unittest-api_client frontend-unittest-web

# ===============================================================
# DOKU
# ===============================================================
doku-build:
	docker build -f tools/markdown/Dockerfile -t md-check .

doku-lint:
	docker run --rm -v "$$PWD:/workspace" md-check markdownlint-cli2 \
		"**/*.md" "#**/.github/pull_request_template.md"

doku-spellchecking:
	docker run --rm -v "$$PWD:/workspace" -w /workspace md-check cspell lint \
		--config /workspace/tools/markdown/cspell.json \
		"**/*.md"

doku-check: doku-lint doku-spellchecking

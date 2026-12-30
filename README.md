<!-- markdownlint-disable MD041 -->

![Steam Player Count Tracker logo](assets/steam_player_count_tracker_logo.svg)

---

This application tracks and stores player count data for selected Steam games.

It visualizes player activity trends over time.

> [!NOTE]
> This is a school project for learning Git and software engineering.
> This project will not be maintained after the semester, and issues or
> pull requests from external contributors cannot be considered because
> it is a graded assignment. If you like our project, feel free to fork it
> and work on your own fork.

---

- [1. Team \& Roles](#1-team--roles)
- [2. Project Idea \& Architecture Overview](#2-project-idea--architecture-overview)
- [3. Scope (Project Scope v1.0)](#3-scope-project-scope-v10)
- [4. Development Process and Community Rules](#4-development-process-and-community-rules)
- [5. Setup](#5-setup)
- [6. Using a Release](#6-using-a-release)
- [7. Usage](#7-usage)
- [8. Documentation](#8-documentation)
- [9. Project structure](#9-project-structure)
- [AI Usage](#ai-usage)
- [Gallery](#gallery)

## 1. Team & Roles

**Team:** Photonware

- **Product Owner:** Delia
- **Scrum Master / Developer:** Thomas
- **Developer:** Mika
- **Developer:** Catherine

---

## 2. Project Idea & Architecture Overview

The objective of this project is to collect historical data on player
activity and the popularity of selected Steam games.
The data is displayed in a clear and understandable way.

- **Data Source:** [Steam Web API](https://developer.valvesoftware.com/wiki/Steam_Web_API)
  (Fetches current player counts via API endpoints).
- **Logic:** A background process regularly queries current player counts from Steam.
  The retrieved data is processed and stored in the database.
- **Data Storage:** Received data points are stored in a database alongside a timestamp.
- **Visualization:** A dashboard/frontend visualizes player count trends across various timeframes
  (e.g., daily, weekly, or monthly views).

---

## 3. Scope (Project Scope v1.0)

- Automated fetching of current player numbers for a predefined list of Steam games (e.g., top 5–10 selected games).
- Storing history of data points (timestamp, game ID, player count) in a database.
- Simple visualization (e.g., line chart) of the player count trend per game.

---

## 4. Development Process and Community Rules

- **Code review:** Every pull request needs at least one approving review before it is merged into `main`.
- **Branching:** Each issue is worked on in its own branch, named after the issue.
- **Issue planning:** Every issue has a **priority** (3 - high / 2 - medium / 1 - low) and an estimated
  **size** (XS / S / M / L / XL).
- **Definition of Done:** Before an issue can be set to **Ready**, it needs a Definition of Done (DoD):
  a short checklist of what must be true for the issue to count as finished.

More details: [contributing](CONTRIBUTING.md)

## 5. Setup

**Requirements:** [Docker](https://docs.docker.com/engine/install/) with Docker Compose v2, `make` and Git.

1. Clone the repository:

   ```sh
   git clone https://github.com/27ds/steam-player-count-tracker.git
   cd steam-player-count-tracker
   ```

2. Create the environment file and set a database password:

   ```sh
   cp backend/.env.example backend/.env
   nano backend/.env
   ```

   Set `POSTGRES_PASSWORD`. Use only letters and digits, because characters like `@`, `:` or `/`
   break the database connection. `backend/.env` must never be committed.

3. Start backend and frontend:

   ```sh
   make backend-run
   make frontend-up
   ```

   `make backend-run` checks that `backend/.env` exists, downloads the latest images and starts the
   backend and the database.

4. Open the dashboard: <http://localhost:8080>

To stop everything:

```sh
make frontend-down
make backend-down
```

The collected data is kept in the Docker volume of the database. All settings are described in
[Configuration](docs/configuration.md).

## 6. Using a Release

1. Download and extract the ZIP from the [releases page](https://github.com/27ds/steam-player-count-tracker/releases).
2. Create the environment file and set the database credentials:

   ```sh
   cp backend/.env.example backend/.env
   nano backend/.env
   ```
  
    Set `POSTGRES_PASSWORD` to a password of your choice.
    Optionally adjust the settings in `backend/config.toml` and `frontend/config.toml`.

3. Start the application:

   ```sh
   make backend-up
   make frontend-up
   ```

4. Open <http://localhost:8080>.

Docker pulls the images from GHCR on the first start. No build is required.

---

## 7. Usage

- **Dashboard:** Shows all tracked games, a line chart of the player count and the current, peak and
  average player count.
- **Timeframe:** "24h", "7 days" and "30 days" always show the whole timeframe up to now.
  "All" shows the time from the first to the last measurement.
- **Gaps:** If no player count could be collected for more than one hour, the chart shows a gap.
- **Add a game:** Enter the Steam app ID, e.g. `730` for Counter-Strike 2. The ID is the number in the
  Steam store link of the game.
- **Remove a game:** Select it and click "Remove game". This also deletes its collected data.
- **Backend API:** <http://localhost:8000/api/health>, see [API Documentation](docs/api.md).

---

## 8. Documentation

| Document | Content |
| --- | --- |
| [Architecture](docs/architecture.md) | Context, container and component diagrams |
| [Configuration](docs/configuration.md) | All settings in `backend/.env`, `backend/config.toml` and `frontend/config.toml` |
| [Backend Main Program](docs/main.md) | Startup, data collection, threads and shutdown of `main.py` |
| [API](docs/api.md) | Endpoints, responses and status codes of the backend API |
| [DB Client](docs/db_client.md) | Database schema and methods of the database client |
| [Docker Setup](docs/docker.md) | Containers, build targets and CI images |
| [Release](docs/release.md) | Versioning, release workflow and published images |
| [Contributing](CONTRIBUTING.md) | Branch names, commit messages, checks and pull requests |

---

## 9. Project structure

```text
steam-player-count-tracker/
├── .github/
│   ├── ISSUE_TEMPLATE/          # Templates for bugs, features and documentation
│   ├── workflows/
│   │   ├── Markdown.yml         # Markdown lint, link check and spellcheck
│   │   ├── Python.yml           # Backend format, lint, typecheck and unit tests
│   │   ├── Release.yml          # Builds and publishes a release
│   │   └── Test_image.yml       # Builds the CI image for the backend
│   └── pull_request_template.md
├── assets/                      # Logo
├── backend/                     # Collects player counts and provides the API
│   ├── src/
│   │   ├── main.py              # Entry point: starts all parts
│   │   ├── api.py               # Flask API routes
│   │   ├── data_grabber.py      # Background thread that collects player counts
│   │   ├── db_client.py         # PostgreSQL access
│   │   └── steam_client.py      # Steam Web API requests
│   ├── tests/                   # Unit tests
│   ├── config.toml              # Collection interval and default games
│   ├── .env.example             # Template for backend/.env (database login, port)
│   ├── Dockerfile
│   ├── docker-compose.yaml      # Released backend image and PostgreSQL database
│   ├── docker-compose.dev.yaml  # Development override (local code)
│   └── pyproject.toml           # Python dependencies and tool settings
├── frontend/                    # Web dashboard
│   ├── src/
│   │   ├── main.py              # Entry point of the frontend server
│   │   ├── web.py               # Flask routes, forwards requests to the backend
│   │   ├── api_client.py        # HTTP client for the backend API
│   │   ├── static/              # JavaScript, CSS and logo
│   │   └── templates/           # HTML page
│   ├── tests/                   # Unit tests
│   ├── config.toml              # Port and backend address
│   ├── Dockerfile
│   ├── docker-compose.yaml      # Released frontend image
│   ├── docker-compose.dev.yaml  # Development override (local code)
│   └── pyproject.toml
├── docs/                        # Project documentation
├── tools/markdown/              # Docker image and word list for the Markdown checks
├── .editorconfig                # Editor settings (indentation, line endings)
├── .gitattributes               # Files left out of the release ZIP
├── .gitignore
├── .markdownlint-cli2.yaml      # Markdown lint rules
├── CONTRIBUTING.md
├── LICENSE
├── Makefile                     # Shortcut commands for Docker, checks and tests
├── README.md
└── version                      # Current version number
```

---

## AI Usage

- **Documentation:** Originally written manually and subsequently refined with AI
  assistance to optimize its structure, grammar, and clarity.
- **Frontend:** Developed with AI assistance (Claude).

---

## Gallery

Placeholder, will be replaced
![Placeholder](assets/steam_player_count_tracker_logo.svg)

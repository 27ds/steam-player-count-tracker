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

- [Steam Player Count Tracker](#steam-player-count-tracker)
  - [1. Team \& Roles](#1-team--roles)
  - [2. Project Idea \& Architecture Overview](#2-project-idea--architecture-overview)
  - [3. Scope (Project Scope v1.0)](#3-scope-project-scope-v10)
  - [4. Development Process and Community Rules](#4-development-process-and-community-rules)
  - [5. Setup](#5-setup)
  - [6. Using a Release](#6-using-a-release)
  - [7. Project structure](#7-project-structure)
  - [AI Usage](#ai-usage)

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
- **Issue planning:** Every issue has a **priority** (3 - high / 2 - medium / 1 - low) and an estimated -
 **size** (XS / S / M / L / XL).
- **Definition of Done:** Before an issue can be set to **Ready**, it needs a Definition of Done (DoD):
  a short checklist of what must be true for the issue to count as finished.

## 5. Setup

Before starting docker set credentials:

```sh
cd backend
cp .env.example .env
nano .env  # add your credentials
```

Then start the backend stack from the repository root:

```sh
make backend-run
```

## 6. Using a Release

1. Download and extract the ZIP from the [releases page](https://github.com/27ds/steam-player-count-tracker/releases).
2. Create the environment file and set the database credentials:

   ```sh
   cp backend/.env.example backend/.env
   nano backend/.env
   ```
  
    Replace `YourPOSTGRES_PASSWORD` with a password of your choice.
    Optionally adjust the settings in `backend/config.toml` and `frontend/config.toml`.

3. Start the application:

   ```sh
   make backend-up
   make frontend-up
   ```

4. Open <http://localhost:8080>.

Docker pulls the images from GHCR on the first start. No build is required.

---

## 7. Project structure

```text
Steam-Player-Count-Tracker/
├── .github/workflows/       # CI/CD pipelines
│   └── ci.yml               # runs lint, typecheck and build on every push / pull request
├── backend/                 # Backend service (Python, pyproject.toml, Dockerfile, etc.)
│   ├── src/                 # Application source code
│   ├── Dockerfile
│   ├── Makefile             # Shortcut commands for build, run, lint, and typecheck
│   ├── docker-compose.yaml  # Central Docker configuration for orchestration
│   └── pyproject.toml       # Python dependencies and tool settings
│   └── .env.example         # Add Database Password into env File
├── docs/
│   ├── architecture.md      # System overview: components and how they interact
│   ├── dev_environment.md   # How to set up and run the project locally
│   └── retro.md             # Sprint retrospectives: what went well, what to improve
├── frontend/                # Web-based frontend (package.json, Dockerfile, etc.)
│   ├── src/                 # Frontend source code
│   ├── Dockerfile
│   ├── Makefile             # Shortcut commands for build, run, lint, and typecheck
│   └── docker-compose.yaml  # Docker configuration for the frontend service
├── .dockerignore
├── .editorconfig            # Coding styles & whitespace standardization for editors
├── .env.example             # Template for environment variables; copy to .env (never commit .env)
├── .gitignore
├── README.md                # Project overview, quick start and links to docs
├── config.conf              # Configuration file (e.g., ports, etc.)
└── version
```

---

## AI Usage

The documentation was originally written manually and subsequently refined with AI
assistance to optimize its structure, grammar, and clarity.

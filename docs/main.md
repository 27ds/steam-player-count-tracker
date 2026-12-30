# Backend Main Program (`main.py`)

`backend/src/main.py` is the entry point of the backend.
It reads the settings, creates all parts of the backend, connects them and keeps the program running
until it is stopped.

## Table of Contents

- [Backend Main Program (`main.py`)](#backend-main-program-mainpy)
  - [Table of Contents](#table-of-contents)
  - [Responsibilities](#responsibilities)
  - [Startup Flow](#startup-flow)
  - [Environment Variables](#environment-variables)
  - [Configuration (`config.toml`)](#configuration-configtoml)
  - [API Callbacks (`HandleAPI`)](#api-callbacks-handleapi)
  - [Data Collection (`DataGrabber`)](#data-collection-datagrabber)
  - [Threads](#threads)
  - [Shutdown](#shutdown)
  - [Error Handling](#error-handling)
  - [Testing](#testing)

---

## Responsibilities

| Task | Where |
| --- | --- |
| Read environment variables | `init_env_var()` |
| Read and check `config.toml` | `init_config()` |
| Connect to the database | `DBClient` (`db_client.py`) |
| Answer API requests | `HandleAPI` (callbacks for `APIApp` in `api.py`) |
| Add the default games | `HandleAPI.add_game()` for each ID in `config.toml` |
| Collect player counts in the background | `DataGrabber` (`data_grabber.py`) |
| Run the web server | Werkzeug `make_server()` in its own thread |
| Stop cleanly on `docker stop` / Ctrl+C | `handle_sigterm()` and `stop_event` |

---

## Startup Flow

```mermaid
    flowchart TD
    start([python src/main.py]) --> signals[Register SIGTERM / SIGINT handler]
    signals --> env[init_env_var: read environment variables]
    env --> config[init_config: read and check config.toml]
    config --> db[DBClient: connect, create tables]
    db --> handle[HandleAPI: callbacks for the API]
    handle --> api[APIApp: Flask routes]
    api --> defaults{init_default_list?}
    defaults -- Yes --> add[add_game for each default game ID]
    defaults -- No --> grabber
    add --> grabber[DataGrabber.start: background thread]
    grabber --> server[Web server thread: serve_forever]
    server --> wait[Main thread waits for stop_event]
```

1. **Signals:** `SIGTERM` (sent by `docker stop`) and `SIGINT` (Ctrl+C) both call `handle_sigterm()`.
2. **Logging:** Level `INFO`, format `time [LEVEL] module: message`.
3. **Environment variables** and **config** are read and checked. If something is missing or invalid,
   the program stops with exit code `1` (see [Error Handling](#error-handling)).
4. **Database:** `DBClient` connects to PostgreSQL and creates the tables `games` and `game_infos`
   if they do not exist yet.
5. **API:** `APIApp` receives the methods of `HandleAPI` as callbacks. The API itself never talks to the
   database or to Steam directly.
6. **Default games:** If `init_default_list = true`, every ID from `default_game_id_list` is added.
   Games that are already stored or unknown on Steam are skipped with a warning.
7. **Data collection** starts in a background thread.
8. **Web server** starts in its own thread on `APP_HOST:APP_PORT`.
9. The **main thread** waits until `stop_event` is set.

---

## Environment Variables

The variables are set in `backend/.env` (template: `backend/.env.example`) and passed to the container by
`backend/docker-compose.yaml`.

| Variable | Example | Purpose |
| --- | --- | --- |
| `DATABASE_URL` | `postgresql://user:password@db:5432/mydb` | Connection to PostgreSQL. Built by Docker Compose from `POSTGRES_USER` and `POSTGRES_PASSWORD`. |
| `APP_HOST` | `0.0.0.0` | Address the web server listens on. `0.0.0.0` is needed inside Docker. |
| `APP_PORT` | `8000` | Port of the web server. Also used for the port mapping in Docker Compose. |

If one of them is missing, `init_env_var()` logs an error and stops the program with exit code `1`.

> [!IMPORTANT]
> The database password must not contain `@`, `:`, `/`, `#`, `?` or `%`.
> These characters break the `DATABASE_URL` and the backend cannot connect to the database.

---

## Configuration (`config.toml`)

`backend/config.toml` is read by `init_config()`.

| Setting | Type | Meaning |
| --- | --- | --- |
| `update_interval` | int, > 0 | Seconds between two collection rounds |
| `sync_target` | int, > 0 | Start rounds on a time grid, e.g. `60` = at full minutes |
| `safety_delay` | int, > 0 | Minimum wait in seconds after each round |
| `games.init_default_list` | bool | Add the default games at startup |
| `games.default_game_id_list` | list of int | Steam app IDs of the default games |

The three time settings are checked at startup. The program stops with exit code `1` if one of them is
missing, not an integer (e.g. `"120"` or `60.5`), or not greater than `0`.

---

## API Callbacks (`HandleAPI`)

`HandleAPI` holds the database client and provides one method per API endpoint.
`APIApp` (`api.py`) turns the return values into HTTP responses.

| Method | Endpoint | Returns | Behavior |
| --- | --- | --- | --- |
| `get_games()` | `GET /api/get_games` | list of games | All stored games from the database |
| `add_game(game_id)` | `GET /api/add_game/<id>` | `bool` | `False` if the game is already stored or Steam knows no game with this ID; otherwise the name is fetched from Steam and the game is stored |
| `remove_game(game_id)` | `GET /api/remove_game/<id>` | `bool` | `False` if the game is not stored; otherwise the game and all its data are removed |
| `get_data(game_id)` | `GET /api/get_data/<id>` | list of measurements | All stored player counts of the game, ordered by time |
| `healthcheck()` | `GET /api/health` | `bool` | `True` if the database answers (`DBClient.healthcheck()`) |

See [API Documentation](api.md) for the HTTP status codes and response formats.

> [!NOTE]
> `get_data()` does not check whether the game exists. An unknown game ID returns an empty list,
> the same as a stored game without measurements.

---

## Data Collection (`DataGrabber`)

`DataGrabber` (`data_grabber.py`) runs in a background thread and is started by `main.py`.

```mermaid
flowchart TD
    start([start]) --> sync[Wait for the next sync_target grid point]
    sync --> round[For each stored game: fetch player count, save it, wait 1 s]
    round --> safety[Wait safety_delay]
    safety --> check{Round longer than update_interval?}
    check -- Yes --> warn[Log a warning, skip to the next time slot]
    check -- No --> sleep
    warn --> sleep[Sleep until the next update_interval slot]
    sleep --> stop{stop_event set?}
    stop -- No --> round
    stop -- Yes --> done([end])
```

- All counts of one round share **one timestamp**, so they can be compared in the frontend.
- A failed Steam request returns `-1`. That game is skipped for this round.
- The 1 s pause between two games avoids `HTTP 429 (Too Many Requests)` from Steam.
- Every wait uses `stop_event.wait()`, so a stop request ends the thread at once.

---

## Threads

| Thread | Started by | Job |
| --- | --- | --- |
| Main thread | Python | Startup, then waits for `stop_event` and shuts the server down |
| Data grabber | `DataGrabber.start()` | Collects player counts in a loop |
| Web server | `threading.Thread(target=server.serve_forever)` | Answers API requests (`threaded=True`: one thread per request) |

Both background threads are daemon threads, so they can never keep the program alive on their own.

---

## Shutdown

```mermaid
sequenceDiagram
    participant Docker as docker stop / Ctrl+C
    participant Main as Main thread
    participant Grabber as DataGrabber
    participant Server as Web server

    Docker->>Main: SIGTERM / SIGINT
    Main->>Main: handle_sigterm sets stop_event
    Main->>Grabber: stop_event ends every wait
    Main->>Server: server.shutdown(), server_close()
    Main->>Server: join (max. 5 s)
```

`stop_event` is a `threading.Event` shared by all parts. When it is set, the main loop ends, the web
server is shut down, and the data grabber leaves its loop at the next wait.

---

## Error Handling

| Situation | Behavior |
| --- | --- |
| Environment variable missing | Error log, exit code `1` |
| `config.toml` missing or invalid TOML | Error log, exit code `1` |
| Time setting missing, not an integer or not greater than `0` | Error log, exit code `1` |
| Default game ID unknown on Steam | Warning, game is skipped |
| Default game already stored | Warning, game is skipped |
| Steam request fails during collection | Game is skipped for this round |
| Collection round takes longer than `update_interval` | Warning, the next time slot is skipped |
| Database not reachable at startup | `DBClient` raises an error and the program stops |

Exit code `1` lets Docker and the CI see that the start failed.

---

## Testing

The tests for `main.py` are in `backend/tests/test_main.py`. They use `unittest.mock.MagicMock`
instead of the real database and Steam client.

```bash
make backend-unittest-main
```

`main.py` imports the other modules without the `src.` prefix (e.g. `from api import APIApp`),
so the tests need `PYTHONPATH=src`. The Makefile target and the CI pipeline set it.
`main()` itself is not unit-tested, because it starts the database connection, threads and the web server.

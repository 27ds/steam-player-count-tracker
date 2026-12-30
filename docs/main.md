# Backend Main Program (`main.py`)

`backend/src/main.py` is the entry point of the backend.
It reads the settings, creates all parts of the backend, connects them and keeps the program running
until it is stopped.

## Table of Contents

- [Backend Main Program (`main.py`)](#backend-main-program-mainpy)
  - [Table of Contents](#table-of-contents)
  - [Responsibilities](#responsibilities)
  - [Startup Flow](#startup-flow)
  - [Startup Flow](#startup-flow-1)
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

## Startup Flow

When the backend starts (`python src/main.py`), it goes through these steps in order:

1. **Prepare for stopping:** `docker stop` and Ctrl+C will later end the program cleanly.
2. **Start logging:** From now on, every step writes a short message to the log.
3. **Read the environment variables** from `backend/.env` (database address, host, port).
   If one is missing, the program stops.
4. **Read `config.toml`** and check the settings. If the file is missing or a setting is wrong,
   the program stops.
5. **Connect to the database** and create the tables if they do not exist yet.
   If the database cannot be reached, the program stops.
6. **Set up the API**, so it can answer requests from the frontend.
7. **Add the default games** from `config.toml` (only if `init_default_list = true`).
   Games that are already stored or unknown on Steam are skipped.
8. **Start the data collection** in the background. From now on, the player counts are fetched regularly.
9. **Start the web server** in the background, so the API can be reached.
10. **Wait** until the program is told to stop.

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

`DataGrabber` (`data_grabber.py`) runs in a background thread and is started by `main.py`. It works like this:

1. **Wait for a good start time:** The first round starts on a fixed time grid (`sync_target`),
   e.g. at the next full minute. So the measurements are taken at even times.
2. **Go through all stored games:** For each game, ask Steam for the current player count
   and save it in the database. Then wait 1 second before the next game, so Steam does not block the requests.
3. **Use one time for the whole round:** All player counts of one round are saved with the same timestamp,
   so they can be compared in the chart.
4. **Skip failed requests:** If Steam does not answer for a game, that game is skipped in this round
   and tried again in the next one.
5. **Short pause:** After each round, wait `safety_delay` seconds.
6. **Wait for the next round:** Sleep until the next round is due (`update_interval`).
   If a round took longer than `update_interval`, a warning is logged and the next time slot is skipped.
7. **Repeat** from step 2 until the backend is stopped. A stop request ends every waiting time immediately.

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

The backend stops cleanly when it is told to stop, either by `docker stop` (or `make backend-down`)
or by pressing Ctrl+C in the terminal. It works like this:

1. **The stop request arrives:** The program notices it and sets a shared stop signal.
   All parts of the backend can see this signal.
2. **The data collection stops:** It notices the stop signal right away, even while it is waiting,
   and ends its loop. A round that is running is not finished.
3. **The web server stops:** It stops accepting new requests and is shut down.
4. **The program waits a moment:** It gives the web server up to 5 seconds to finish, then ends.

Because of this, `docker stop` does not have to wait or kill the backend. Without a clean shutdown,
Docker would wait 10 seconds and then end the container by force.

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

# API Documentation

**Project:** Steam Player Count Tracker  
**Implementation:** Flask (`APIApp` in `api.py`)  
**Format:** JSON

The API provides endpoints for managing Steam games, retrieving stored player counts, and checking application
health. Business logic is provided through callbacks from `main.py`.

## General Information

- **Base path:** `/api`
- **Response format:** JSON generated with `jsonify()`
- **Authentication:** Not implemented in the provided API code.
- **Example base URL:** `http://localhost:8000` (only if Flask runs on this port).
- **Parameter:** `game_id` is an integer in the URL path. Flask’s `int` converter normally accepts positive
  integers; invalid values may be rejected during routing with a 404 response.

## API Endpoints Overview

| Endpoint | Method | Parameter | Success Status | Error Status | Purpose |
| --- | --- | --- | --- | --- | --- |
| `/api/get_games` | GET | – | `200` | – | Returns all stored games. |
| `/api/add_game/<int:game_id>` | GET | `game_id` (int, > 0) | `201` | `400`, `409` | Adds a game (`400` from handler validation, `409` if the game cannot be added). |
| `/api/remove_game/<int:game_id>` | GET | `game_id` (int) | `200` | `404` | Removes a game (`404` if not found). |
| `/api/get_data/<int:game_id>` | GET | `game_id` (int) | `200` | – | Returns stored player count data for a `game_id`. |
| `/api/health` | GET | – | `200` | `503` | Checks application health. |

> **Note:** The table reflects the methods registered in the supplied code.
> Both `add_game` and `remove_game` currently use GET.

## 1. Get Games

**Request:** `GET /api/get_games`  
**Callback:** `on_get_games()`  
**Success:** `200 OK`

Example response (illustrative fields):

```json
{
  "status": "success",
  "data": [
    {"game_id": 730, "game_name": "Counter-Strike 2"}
  ]
}
```

The exact structure of the entries in `data` is determined by the callback in `main.py`.

## 2. Add Game

**Request:** `GET /api/add_game/730`  
**Parameter:** `game_id` (int, positive)  
**Callback:** `on_add_game(game_id)`

**Success, 201 Created:**

```json
{
  "status": "success",
  "message": "Game added successfully",
  "game_id": 730
}
```

**Error cases:**

- `400 Bad Request`: `game_id must be positive` (handler validation; non-positive IDs normally cannot reach
  the handler through the current Flask URL converter).
- `409 Conflict`: `Game could not be added`, when the callback returns `False`. The API code does not specify
  the underlying cause.

## 3. Remove Game

**Request:** `GET /api/remove_game/730`  
**Parameter:** `game_id` (int)  
**Callback:** `on_remove_game(game_id)`

**Success, 200 OK:**

```json
{
  "status": "success",
  "message": "Game removed successfully",
  "game_id": 730
}
```

**Error, 404 Not Found:**

```json
{
  "status": "error",
  "message": "Game not found",
  "game_id": 730
}
```

## 4. Get Player Count Data

**Request:** `GET /api/get_data/730`  
**Parameter:** `game_id` (int)  
**Callback:** `on_get_data(game_id)`  
**Success:** `200 OK`

Example response (illustrative fields and value):

```json
{
  "status": "success",
  "game_id": 730,
  "data": [
    {"timestamp": "Mon, 14 Dec 2026 12:00:00 GMT", "player_count": 123456}
  ]
}
```

The callback returns a list of dictionaries. Field names depend on `main.py`; Flask serializes
`datetime` values when producing JSON. In the supplied code, an empty list also returns `200`.

## 5. Health Check

**Request:** `GET /api/health`  
**Callback:** `on_health()`

**Success, 200 OK:**

```json
{
  "status": "success",
  "message": "Application is healthy"
}
```

**Error, 503 Service Unavailable:**

```json
{
  "status": "error",
  "message": "Application is unhealthy"
}
```

## HTTP Status Codes

| Code | Meaning | Usage in the API |
| --- | --- | --- |
| `200` | OK | Successful retrieval, removal, or health check |
| `201` | Created | Game successfully added |
| `400` | Bad Request | Invalid game ID when adding (handler validation) |
| `404` | Not Found | Game not found when removing; also possible for invalid URL paths |
| `409` | Conflict | Game could not be added |
| `503` | Service Unavailable | Health check reports a failure |

Unhandled exceptions in callbacks may also cause a server error (`500`).

## Architecture: Callback Interface

The API does not access database or Steam client objects directly. Instead, `APIApp`
receives the following callbacks during initialization:

| Callback | Type | Purpose |
| --- | --- | --- |
| `on_get_games` | `Callable[[], list[dict[str, int \| str]]]` | List games |
| `on_add_game` | `Callable[[int], bool]` | Add a game |
| `on_remove_game` | `Callable[[int], bool]` | Remove a game |
| `on_get_data` | `Callable[[int], list[dict[str, datetime \| int]]]` | Retrieve player counts |
| `on_health` | `Callable[[], bool]` | Check health |

## 7. Testing the API

### 7.1 Automated Unit Tests

The API is tested using Python `unittest`, Flask’s test client, and `unittest.mock.MagicMock`.
The tests are located in `backend/tests/test_api.py`. Mock callbacks isolate the API from the
database and Steam client.

| Test | Expected result |
| --- | --- |
| `test_get_games_returns_tracked_games` | Returns game data with `200` |
| `test_add_game_stores_valid_game` | Adds a game with `201` |
| `test_add_game_rejects_duplicate` | Returns `409` when the callback rejects a game |
| `test_add_game_rejects_invalid_id` | Checks invalid IDs and their HTTP responses |
| `test_remove_game_success` | Removes a game with `200` |
| `test_remove_game_reports_missing_game` | Returns `404` for a missing game |
| `test_get_data_returns_player_counts` | Returns player count data with `200` |
| `test_health_success` | Returns `200` for a healthy application |
| `test_health_failure` | Returns `503` for an unhealthy application |

Run from the `backend` directory, with dependencies installed and the repository’s Python import path configured:

```bash
PYTHONPATH=. python3 -m unittest tests.test_api -v
```

**Test implementation note:** The provided invalid-ID test expects `400` for `/api/add_game/0`.
Flask’s default `<int:game_id>` route converter normally rejects `0` before the handler runs,
returning `404`. The test expectation and routing behavior should be aligned.

### 7.2 Manual API Testing

With the API running locally on port 8000, the endpoints can also be tested using `curl`:

```bash
curl http://localhost:8000/api/get_games
curl http://localhost:8000/api/add_game/730
curl http://localhost:8000/api/remove_game/730
curl http://localhost:8000/api/get_data/730
curl http://localhost:8000/api/health
```

**Warning:** Successful calls to `add_game` and `remove_game` modify data.

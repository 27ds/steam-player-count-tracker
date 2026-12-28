# DB Client Documentation

**Project:** Steam Player Count Tracker  
**Implementation:** psycopg 3 (`DBClient` in `db_client.py`)  
**Database:** PostgreSQL 18

The DB client stores Steam games and their player counts in PostgreSQL and provides them to the rest of the
backend. It is the only component that accesses the database directly. It is used by `main.py`, which passes
the data on to the API.

## General Information

- **Connection:** Passed as `env_vars["dsn"]` during initialization, e.g.
  `postgresql://postgres:<password>@db:5432/mydb` (built from `DATABASE_URL` in `docker-compose.yaml`).
- **Connections:** Every method opens its own connection and closes it when it is done. Changes are committed
  automatically at the end of the `with` block and rolled back if an error occurs.
- **Tables:** Created on initialization with `CREATE TABLE IF NOT EXISTS`. Existing tables and data are not changed.
- **Queries:** All queries with values use Python t-strings, so psycopg escapes the values (no SQL injection).
- **Time zone:** Timestamps are stored as `TIMESTAMPTZ` (UTC).
- **Logging:** Errors are logged with the module logger `logging.getLogger(__name__)`.

## DB Client Methods Overview

| Method | Parameter | Return Value | Purpose |
| --- | --- | --- | --- |
| `add_game` | `game_id` (int), `game_name` (str) | `bool` | Adds a game (`False` if it already exists). |
| `get_games` | – | `list[dict]` | Returns all stored games, sorted by name. |
| `game_exists` | `game_id` (int) | `bool` | Checks whether a game is stored. |
| `remove_game` | `game_id` (int) | `bool` | Removes a game and its player counts (`False` if not found). |
| `add_data` | `game_id` (int), `player_count` (int), `time` (datetime, optional) | `bool` | Stores a player count (`False` if negative or game unknown). |
| `get_data` | `game_id` (int) | `list[dict]` | Returns all player counts of a game, oldest first. |
| `healthcheck` | – | `bool` | Checks whether the database is reachable. |

## Database Schema

```mermaid
erDiagram
    games ||--o{ game_infos : "has"
    games {
        INTEGER game_id PK
        TEXT game_name
    }
    game_infos {
        INTEGER game_id PK, FK
        TIMESTAMPTZ time PK
        INTEGER player_count
    }
```

**Table `games`:**

| Column | Type | Description |
| --- | --- | --- |
| `game_id` | `INTEGER PRIMARY KEY` | Steam app ID, e.g. `730` for Counter-Strike 2. |
| `game_name` | `TEXT NOT NULL` | Name of the game. |

**Table `game_infos`:**

| Column | Type | Description |
| --- | --- | --- |
| `game_id` | `INTEGER NOT NULL` | References `games.game_id` with `ON DELETE CASCADE`. |
| `time` | `TIMESTAMPTZ NOT NULL DEFAULT now()` | When the player count was measured. |
| `player_count` | `INTEGER NOT NULL` | Number of current players. |

The primary key `(game_id, time)` allows only one player count per game and point in time. Because of
`ON DELETE CASCADE`, deleting a game also deletes all its player counts.

## 1. Add Game

**Call:** `db.add_game(730, "Counter-Strike 2")`  
**Parameter:** `game_id` (int), `game_name` (str)  
**Returns:** `bool`

```sql
INSERT INTO games (game_id, game_name) VALUES (730, 'Counter-Strike 2')
ON CONFLICT (game_id) DO NOTHING
```

**Success:** `True`, the game was added.

**Error cases:**

- `False`: The game already exists. `ON CONFLICT DO NOTHING` skips the insert and the error
  `Game 730: Counter-Strike 2 already exists in db.` is logged.

## 2. Get Games

**Call:** `db.get_games()`  
**Returns:** `list[dict[str, int | str]]`

Example return value:

```python
[
    {"game_id": 730, "game_name": "Counter-Strike 2"},
    {"game_id": 526870, "game_name": "Satisfactory"},
]
```

The games are sorted by `game_name`. If no games are stored, an empty list is returned.

## 3. Game Exists

**Call:** `db.game_exists(730)`  
**Parameter:** `game_id` (int)  
**Returns:** `bool`

Returns `True` if the game is stored in `games`, otherwise `False`. Nothing is logged.

## 4. Remove Game

**Call:** `db.remove_game(730)`  
**Parameter:** `game_id` (int)  
**Returns:** `bool`

**Success:** `True`, the game and all its player counts were removed (`ON DELETE CASCADE`).

**Error cases:**

- `False`: The game does not exist. The error `Game 730 does not exist in db.` is logged.

## 5. Add Player Count Data

**Call:** `db.add_data(730, 1250000)` or `db.add_data(730, 1250000, measured_at)`  
**Parameter:** `game_id` (int), `player_count` (int), `time` (datetime, optional)  
**Returns:** `bool`

If `time` is not given, the database sets the current time with `now()`. When several games are measured in
one round, the same timestamp can be passed for all of them:

```python
from datetime import UTC, datetime

measured_at = datetime.now(UTC)
db.add_data(730, 1250000, measured_at)
db.add_data(526870, 9396, measured_at)
```

**Success:** `True`, the player count was stored.

**Error cases:**

- `False`: `player_count` is negative (`-1` means the Steam request failed). The database is not accessed.
- `False`: The game does not exist. The `ForeignKeyViolation` is caught and the error
  `Cannot add data: game 730 does not exist.` is logged.

## 6. Get Player Count Data

**Call:** `db.get_data(730)`  
**Parameter:** `game_id` (int)  
**Returns:** `list[dict[str, datetime | int]]`

Example return value:

```python
[
    {"time": datetime(2026, 12, 14, 12, 0, tzinfo=UTC), "player_count": 123456},
    {"time": datetime(2026, 12, 14, 12, 5, tzinfo=UTC), "player_count": 124010},
]
```

The entries are sorted by `time`, oldest first. If the game has no data or does not exist, an empty list is
returned.

## 7. Health Check

**Call:** `db.healthcheck()`  
**Returns:** `bool`

Runs `SELECT 1` with a connection timeout of 3 seconds. It is used by the `/api/health` endpoint.

**Success:** `True`, the database is reachable.

**Error cases:**

- `False`: The database is not reachable. The `psycopg.Error` is caught and
  `Database healthcheck failed: ...` is logged.

## Return Values and Errors

| Situation | Method | Result | Logged |
| --- | --- | --- | --- |
| Game already exists | `add_game` | `False` | Yes |
| Game not found | `remove_game` | `False` | Yes |
| Negative player count | `add_data` | `False` | No |
| Game not found | `add_data` | `False` | Yes |
| Game not found | `get_data` | `[]` | No |
| Database not reachable | `healthcheck` | `False` | Yes |

Other database errors (e.g. wrong password or database not reachable in other methods) are not caught and
are raised to the caller.

## 8. Testing the DB Client

### 8.1 Automated Unit Tests

The DB client is tested using Python `unittest` and `unittest.mock`. The tests are located in
`backend/tests/test_db_client.py`. `psycopg.connect` is mocked, so no database is needed.

| Method | What is tested |
| --- | --- |
| `add_game` | SQL and values of the query, `True` for a new game, `False` and error log for an existing game |
| `get_games` | SQL of the query and the returned list |
| `game_exists` | `True` if a row is found, `False` otherwise |
| `remove_game` | `True` for a removed game, `False` and error log for a missing game |
| `add_data` | Query with and without `time`, `False` for negative values, `False` and error log for an unknown game |
| `get_data` | SQL and values of the query and the returned list |
| `healthcheck` | `True` for a reachable database, `False` and error log on `psycopg.Error` |

Every query is also checked to be a `Template`, so an accidental f-string makes the test fail.

```bash
make backend-unittest-db_client
```

### 8.2 Manual Database Testing

With the backend stack running (`make backend-up`), the database can be inspected using `psql`:

```bash
docker compose -f ./backend/docker-compose.yaml exec db psql -U postgres -d mydb
```

```sql
SELECT * FROM games;
SELECT * FROM game_infos WHERE game_id = 730 ORDER BY time DESC LIMIT 10;
```

**Warning:** `docker compose down -v` deletes the `db_data` volume and all stored data. This is needed after
changing the schema, because `CREATE TABLE IF NOT EXISTS` does not update existing tables.

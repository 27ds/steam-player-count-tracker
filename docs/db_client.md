# DB Client Documentation

`DBClient` in `backend/src/db_client.py` is the only part of the backend that accesses PostgreSQL.
`main.py` uses it to store player counts from the Steam client and to provide them to the API.

The connection string is passed as `env_vars["dsn"]`, e.g. `postgresql://postgres:<password>@db:5432/mydb`.
On startup, the client creates the tables with `CREATE TABLE IF NOT EXISTS`. Every method opens its own
connection, commits on success and rolls back on errors.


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

```python
db.add_game(730, "Counter-Strike 2")
```

Uses `ON CONFLICT (game_id) DO NOTHING`. Returns `False` and logs an error if the game already exists.

## 2. Get Games

```python
db.get_games()
# [{"game_id": 730, "game_name": "Counter-Strike 2"}, {"game_id": 526870, "game_name": "Satisfactory"}]
```

Sorted by `game_name`. Returns `[]` if no games are stored.

## 3. Game Exists

```python
db.game_exists(730)
```

Returns `True` if the game is stored, otherwise `False`. Nothing is logged.

## 4. Remove Game

```python
db.remove_game(730)
```

Also removes all player counts of the game. Returns `False` and logs an error if the game does not exist.

## 5. Add Player Count Data

```python
db.add_data(730, 1250000)
```

If `time` is not given, the database uses `now()`. To store all games of one measurement round with the
same timestamp, pass it explicitly:

```python
measured_at = datetime.now(UTC)
db.add_data(730, 1250000, measured_at)
db.add_data(526870, 9396, measured_at)
```

Returns `False` if:

- `player_count` is negative (`-1` means the Steam request failed). The database is not accessed and
  nothing is logged.
- the game does not exist. The `ForeignKeyViolation` is caught and an error is logged.

## 6. Get Player Count Data

```python
db.get_data(730)
# [{"time": datetime(2026, 12, 14, 12, 0, tzinfo=UTC), "player_count": 123456}, ...]
```

Sorted by `time`, oldest first. Returns `[]` if the game has no data or does not exist.

## 7. Health Check

```python
db.healthcheck()
```

Runs `SELECT 1` with a connection timeout of 3 seconds and is used by `/api/health`.
Returns `False` and logs an error if the database is not reachable.

Other database errors, e.g. a wrong password, are not caught in any method and are raised to the caller.

## 8. Testing

### 8.1 Unit Tests

The tests in `backend/tests/test_db_client.py` mock `psycopg.connect`, so no database is needed.
They check the SQL and values of every query, the return values and the error logs. Every query must be a
t-string (`Template`), so an f-string, which would allow SQL injection, makes the test fail.

```bash
make backend-unittest-db_client
```

### 8.2 Manual Testing

With the backend running (`make backend-up`), the database can be inspected using `psql`:

```bash
docker compose -f ./backend/docker-compose.yaml exec db psql -U postgres -d mydb
```

```sql
SELECT * FROM games;
SELECT * FROM game_infos WHERE game_id = 730 ORDER BY time DESC LIMIT 10;
```

After changing the schema, run `docker compose down -v` to recreate the tables. This deletes all stored data.

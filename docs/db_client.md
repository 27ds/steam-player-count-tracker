# DB Client Documentation

**Project:** Steam Player Count Tracker  
**Implementation:** psycopg 3 (`DBClient` in `db_client.py`)  
**Database:** PostgreSQL 18

The DB client stores Steam games and their player counts in PostgreSQL and provides them to the rest of the
backend. It is the only component that accesses the database directly. It is used by `main.py`, which passes
the data on to the API.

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

## Notes

- Queries use t-strings (`t"..."`), so psycopg escapes the values. Never use f-strings for SQL.
- After changing the schema, run `docker compose down -v`. This deletes all stored data.

## Tests

```bash
make backend-unittest-db_client

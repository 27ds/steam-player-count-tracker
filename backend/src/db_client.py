"""Database client for storing Steam player count data in PostgreSQL."""

import logging
import os
from datetime import UTC, datetime

import psycopg
from psycopg import errors
from psycopg.rows import dict_row

logger = logging.getLogger(__name__)

class DBClient:
    """Database client which interacts with the PostgreSQL Database."""

    def __init__(self) -> None:
        dsn = os.environ.get("DATABASE_URL")
        if not dsn:
            raise RuntimeError("Environment variable DATABASE_URL is not set.")
        self._dsn: str = dsn
        self._create_tables()

    def healthcheck(self) -> bool:
        """Check whether the database is reachable and answers queries.

        Returns:
            True if the database is healthy, otherwise False.
        """
        try:
            with psycopg.connect(self._dsn, connect_timeout=3) as conn:
                conn.execute("SELECT 1").fetchone()
        except psycopg.Error as e:
            logger.error("Database healthcheck failed: %s", e)
            return False
        return True

    def _db_connect(self) -> psycopg.Connection:
        return psycopg.connect(self._dsn)

    def _create_tables(self) -> None:
        """Create the two tables.

        Games table: game_id and game_name.

        Game_infos table: game_id, time and player_count.
        """
        with self._db_connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS games (
                    game_id   INTEGER PRIMARY KEY,
                    game_name TEXT    NOT NULL
                )
                """
            )

            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS game_infos (
                    game_id      INTEGER     NOT NULL
                                REFERENCES games (game_id) ON DELETE CASCADE,
                    time        TIMESTAMPTZ NOT NULL DEFAULT now(),
                    player_count INTEGER     NOT NULL,
                    PRIMARY KEY (game_id, time)
                )
                """
            )

    def add_game(self, game_id: int, game_name: str) -> bool:
        """Add a game to the games table.

        Args:
            game_id: The ID of the Steam game.
            game_name: The name of the Steam game.

        Returns:
            True if the game was added, False if it already existed in the DB.
        """
        with self._db_connect() as conn, conn.cursor() as cur:
            cur.execute(
                t"INSERT INTO games (game_id, game_name) "
                t"VALUES ({game_id}, {game_name}) "
                t"ON CONFLICT (game_id) DO NOTHING"
            )
            added = cur.rowcount == 1

        if not added:
            logger.error("Game %s: %s already exists in db.", game_id, game_name)

        return added

    def get_games(self) -> list[dict[str, int | str]]:
        """Get all games from the games table.

        Returns:
        A list of games, e.g. [{"game_id": 526870, "game_name": "Satisfactory"}].
        """
        with self._db_connect() as conn, conn.cursor(row_factory=dict_row) as cur:
            cur.execute("SELECT game_id, game_name FROM games ORDER BY game_name")
            return cur.fetchall()

    def add_data(
        self, game_id: int, player_count: int, time: datetime | None = None
    ) -> bool:
        """Add a player count for a game to the game_infos table.

        Args:
            game_id: The ID of the Steam game.
            player_count: The current player count. Negative values
                (failed Steam requests) are ignored.
            time: When the player count was measured. If None, the database
                sets the current time (UTC) automatically.

        Returns:
            True if data was added, otherwise False (e.g. if player_count was negative).
        """
        if player_count < 0:
            return False

        try:
            with self._db_connect() as conn, conn.cursor() as cur:
                if time is None:
                    cur.execute(
                        t"INSERT INTO game_infos (game_id, player_count) "
                        t"VALUES ({game_id}, {player_count})"
                    )
                else:
                    cur.execute(
                        t"INSERT INTO game_infos (game_id, time, player_count) "
                        t"VALUES ({game_id}, {time}, {player_count})"
                    )
        except errors.ForeignKeyViolation:
            logger.error("Cannot add data: game %s does not exist.", game_id)
            return False

        return True

    def get_data(self, game_id: int) -> list[dict[str, datetime | int]]:
        """Get game data ex. a player count for a game, from the game_infos table.

        Args:
            game_id: The ID of the Steam game.
            player_count: The current player count. Negative values
                (failed Steam requests) are ignored.

        Returns:
            A list of game data, e.g. [{"time": datetime(...), "player_count": 9396}].
        """
        with self._db_connect() as conn, conn.cursor(row_factory=dict_row) as cur:
            cur.execute(
                t"SELECT time, player_count FROM game_infos "
                t"WHERE game_id = {game_id} ORDER BY time"
            )
            return cur.fetchall()

    def remove_game(self, game_id: int) -> bool:
        """Remove a game and all its game infos ex. player count.

        Args:
            game_id: The ID of the Steam game.

        Returns:
            True if the game was removed, False if it did not exist in the DB.

        It is enough to just delete it from the games table because it
        was created with ON DELETE CASCADE so it deletes the game infos ex. player count
        automatically
        """
        with self._db_connect() as conn, conn.cursor() as cur:
            cur.execute(t"DELETE FROM games WHERE game_id = {game_id}")
            removed = cur.rowcount == 1

        if not removed:
            logger.error("Game %s does not exist in db.", game_id)
        return removed

    def game_exists(self, game_id: int) -> bool:
        """Check if a game is stored in the games table.

        Args:
            game_id: The ID of the Steam game.

        Returns:
            True if the game exists, otherwise False.
        """
        with self._db_connect() as conn, conn.cursor() as cur:
            cur.execute(t"SELECT 1 FROM games WHERE game_id = {game_id}")
            return cur.fetchone() is not None

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)

    # local test
    game_id = 526870  # Satisfactory

    db = DBClient()
    logger.info("Database initialized, tables created.")

    db.remove_game(game_id)  # clean up from previous test runs
    db.add_game(game_id, "Satisfactory")
    db.add_data(game_id, 9396)
    db.add_data(game_id, -1)  # should be ignored

    db.add_data(730, 5000)  # DB is setting timestamp with now()

    measured_at = datetime.now(UTC)  # timestamp when reading
    db.add_data(730, 5000, measured_at)
    db.add_data(526870, 9396, measured_at)  # two rows, same timestamp

    logger.info("Games: %s", db.get_games())
    logger.info("Data: %s", db.get_data(game_id))

    db.remove_game(game_id)
    logger.info("Games after remove: %s", db.get_games())

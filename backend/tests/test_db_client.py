"""Tests for database operations provided by DBClient."""

import unittest
from datetime import UTC, datetime
from string.templatelib import Template
from unittest.mock import MagicMock, patch

import psycopg
from psycopg import errors
from psycopg.rows import dict_row

from src.db_client import DBClient


@patch.dict("os.environ", {"DATABASE_URL": "postgresql://test"})
class TestDBClient(unittest.TestCase):
    """Tests for database operations provided by DBClient."""

    def _create_client(self, mock_connect: MagicMock) -> tuple[DBClient, MagicMock]:
        """Create a DBClient with a mocked connection and cursor."""
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_connect.return_value.__enter__.return_value = mock_conn
        mock_conn.cursor.return_value.__enter__.return_value = mock_cursor

        db = DBClient()
        mock_cursor.execute.reset_mock()  # ignore CREATE TABLE calls from __init__
        return db, mock_cursor

    def _get_query(self, query: Template) -> tuple[str, tuple]:
        """Return the SQL text and the values of a t-string query."""
        self.assertIsInstance(query, Template)  # fails if an f-string was used
        return "".join(query.strings), query.values

    @patch.dict("os.environ", {}, clear=True)
    def test_init_without_database_url(self) -> None:
        """Error if DATABASE_URL is not set."""
        with self.assertRaises(RuntimeError):
            DBClient()

    @patch("src.db_client.psycopg.connect")
    def test_init_creates_tables(self, mock_connect: MagicMock) -> None:
        """Both tables are created on init."""
        mock_cursor = MagicMock()
        mock_conn = mock_connect.return_value.__enter__.return_value
        mock_conn.cursor.return_value.__enter__.return_value = mock_cursor

        DBClient()

        sql_calls = [call.args[0] for call in mock_cursor.execute.call_args_list]
        self.assertEqual(len(sql_calls), 2)
        self.assertIn("CREATE TABLE IF NOT EXISTS games", sql_calls[0])
        self.assertIn("CREATE TABLE IF NOT EXISTS game_infos", sql_calls[1])

    @patch("src.db_client.psycopg.connect")
    def test_healthcheck_success(self, mock_connect: MagicMock) -> None:
        """Healthcheck returns True if the database answers."""
        db, _ = self._create_client(mock_connect)

        self.assertTrue(db.healthcheck())

    @patch("src.db_client.psycopg.connect")
    def test_healthcheck_failure(self, mock_connect: MagicMock) -> None:
        """Healthcheck returns False and logs an error if the database is down."""
        db, _ = self._create_client(mock_connect)
        mock_connect.side_effect = psycopg.OperationalError("connection refused")

        with self.assertLogs("src.db_client", level="ERROR"):
            self.assertFalse(db.healthcheck())

    @patch("src.db_client.psycopg.connect")
    def test_add_game_success(self, mock_connect: MagicMock) -> None:
        """Game is inserted into the games table."""
        db, mock_cursor = self._create_client(mock_connect)
        mock_cursor.rowcount = 1

        self.assertTrue(db.add_game(730, "Counter-Strike 2"))

        sql, values = self._get_query(mock_cursor.execute.call_args.args[0])
        self.assertIn("INSERT INTO games", sql)
        self.assertIn("ON CONFLICT (game_id) DO NOTHING", sql)
        self.assertEqual(values, (730, "Counter-Strike 2"))

    @patch("src.db_client.psycopg.connect")
    def test_add_game_duplicate(self, mock_connect: MagicMock) -> None:
        """Existing game is not added again and an error is logged."""
        db, mock_cursor = self._create_client(mock_connect)
        mock_cursor.rowcount = 0

        with self.assertLogs("src.db_client", level="ERROR"):
            self.assertFalse(db.add_game(730, "Counter-Strike 2"))

    @patch("src.db_client.psycopg.connect")
    def test_add_data_with_time(self, mock_connect: MagicMock) -> None:
        """Time is inserted if given."""
        db, mock_cursor = self._create_client(mock_connect)
        measured_at = datetime(2026, 11, 24, 9, 0, tzinfo=UTC)

        self.assertTrue(db.add_data(730, 5000, measured_at))

        sql, values = self._get_query(mock_cursor.execute.call_args.args[0])
        self.assertIn("INSERT INTO game_infos (game_id, time, player_count)", sql)
        self.assertEqual(values, (730, measured_at, 5000))

    @patch("src.db_client.psycopg.connect")
    def test_get_games_success(self, mock_connect: MagicMock) -> None:
        """Normal request."""
        db, mock_cursor = self._create_client(mock_connect)
        rows = [
            {"game_id": 730, "game_name": "Counter-Strike 2"},
            {"game_id": 526870, "game_name": "Satisfactory"},
        ]
        mock_cursor.fetchall.return_value = rows

        self.assertEqual(db.get_games(), rows)

    @patch("src.db_client.psycopg.connect")
    def test_get_games_uses_dict_row(self, mock_connect: MagicMock) -> None:
        """Rows are returned as dicts."""
        db, _ = self._create_client(mock_connect)
        mock_conn = mock_connect.return_value.__enter__.return_value

        db.get_games()

        mock_conn.cursor.assert_called_with(row_factory=dict_row)

    @patch("src.db_client.psycopg.connect")
    def test_get_games_empty(self, mock_connect: MagicMock) -> None:
        """No games in the database."""
        db, mock_cursor = self._create_client(mock_connect)
        mock_cursor.fetchall.return_value = []

        self.assertEqual(db.get_games(), [])

    @patch("src.db_client.psycopg.connect")
    def test_add_data_success(self, mock_connect: MagicMock) -> None:
        """Player count is inserted into the game_infos table."""
        db, mock_cursor = self._create_client(mock_connect)

        self.assertTrue(db.add_data(730, 5000))

        sql, values = self._get_query(mock_cursor.execute.call_args.args[0])
        self.assertIn("INSERT INTO game_infos", sql)
        self.assertEqual(values, (730, 5000))

    @patch("src.db_client.psycopg.connect")
    def test_add_data_negative_player_count(self, mock_connect: MagicMock) -> None:
        """-1 from a failed steam request is not stored."""
        db, mock_cursor = self._create_client(mock_connect)

        self.assertFalse(db.add_data(730, -1))

        mock_cursor.execute.assert_not_called()

    @patch("src.db_client.psycopg.connect")
    def test_add_data_unknown_game(self, mock_connect: MagicMock) -> None:
        """Adding data for an unknown game logs an error instead of crashing."""
        db, mock_cursor = self._create_client(mock_connect)
        mock_cursor.execute.side_effect = errors.ForeignKeyViolation()

        with self.assertLogs("src.db_client", level="ERROR"):
            self.assertFalse(db.add_data(999999, 100))

    @patch("src.db_client.psycopg.connect")
    def test_get_data_success(self, mock_connect: MagicMock) -> None:
        """Normal request."""
        db, mock_cursor = self._create_client(mock_connect)
        rows = [
            {"time": datetime(2026, 11, 17, 12, 0, tzinfo=UTC), "player_count": 5000},
            {"time": datetime(2026, 11, 17, 12, 5, tzinfo=UTC), "player_count": 5100},
        ]
        mock_cursor.fetchall.return_value = rows

        data = db.get_data(730)

        self.assertEqual(data, rows)
        sql, values = self._get_query(mock_cursor.execute.call_args.args[0])
        self.assertIn("FROM game_infos", sql)
        self.assertIn("ORDER BY time", sql)
        self.assertEqual(values, (730,))

    @patch("src.db_client.psycopg.connect")
    def test_get_data_empty(self, mock_connect: MagicMock) -> None:
        """No data for this game."""
        db, mock_cursor = self._create_client(mock_connect)
        mock_cursor.fetchall.return_value = []

        self.assertEqual(db.get_data(730), [])

    @patch("src.db_client.psycopg.connect")
    def test_remove_game_success(self, mock_connect: MagicMock) -> None:
        """Game is deleted from the games table."""
        db, mock_cursor = self._create_client(mock_connect)
        mock_cursor.rowcount = 1

        self.assertTrue(db.remove_game(730))

        sql, values = self._get_query(mock_cursor.execute.call_args.args[0])
        self.assertIn("DELETE FROM games", sql)
        self.assertEqual(values, (730,))

    @patch("src.db_client.psycopg.connect")
    def test_remove_game_not_existing(self, mock_connect: MagicMock) -> None:
        """Removing an unknown game logs an error instead of crashing."""
        db, mock_cursor = self._create_client(mock_connect)
        mock_cursor.rowcount = 0

        with self.assertLogs("src.db_client", level="ERROR"):
            self.assertFalse(db.remove_game(999999))

    @patch("src.db_client.psycopg.connect")
    def test_game_exists_true(self, mock_connect: MagicMock) -> None:
        """Existing game is found."""
        db, mock_cursor = self._create_client(mock_connect)
        mock_cursor.fetchone.return_value = (1,)

        self.assertTrue(db.game_exists(730))

        sql, values = self._get_query(mock_cursor.execute.call_args.args[0])
        self.assertIn("FROM games", sql)
        self.assertEqual(values, (730,))

    @patch("src.db_client.psycopg.connect")
    def test_game_exists_false(self, mock_connect: MagicMock) -> None:
        """Unknown game is not found."""
        db, mock_cursor = self._create_client(mock_connect)
        mock_cursor.fetchone.return_value = None

        self.assertFalse(db.game_exists(999999))

if __name__ == "__main__":
    unittest.main()

"""Unit tests for the main program."""

import signal
import unittest
from datetime import UTC, datetime
from typing import Any
from unittest.mock import MagicMock, mock_open, patch

from src import main
from src.main import HandleAPI, handle_sigterm, init_config, init_env_var

VALID_CONFIG = b"""
update_interval = 120
sync_target = 60
safety_delay = 15

[games]
init_default_list = true
default_game_id_list = [730, 570]
"""

VALID_ENV = {
    "DATABASE_URL": "postgresql://user:password@db:0987/mydb",
    "APP_HOST": "0.0.0.0",  # noqa: S104
    "APP_PORT": "8000",
}


class TestHandleAPIGetGames(unittest.TestCase):
    """Tests for HandleAPI.get_game()."""

    def test_returns_games_from_db(self) -> None:
        """The game list form the DB is passed on unchanged."""
        db = MagicMock()
        db.get_games.return_value = [{"game_id": 730, "game_name": "Counter-Strike 2"}]
        games = HandleAPI(db).get_games()
        self.assertEqual(games, [{"game_id": 730, "game_name": "Counter-Strike 2"}])
        db.get_games.assert_called_once_with()

    def test_returns_empty_list(self) -> None:
        """No games in the DB: empty list."""
        db = MagicMock()
        db.get_games.return_value = []
        self.assertEqual(HandleAPI(db).get_games(), [])


@patch("src.main.SteamClient.get_game_name")
class TestHandleAPIAddGame(unittest.TestCase):
    """Tests for HandleAPI.add_game()."""

    def setUp(self) -> None:
        """Mocked DB without any games."""
        self.db = MagicMock()
        self.db.game_exists.return_value = False
        self.handle_api = HandleAPI(self.db)

    def test_adds_new_game(self, mock_get_name: MagicMock) -> None:
        """New game: name from Steam, stored in the DB, True."""
        mock_get_name.return_value = "Counter-Strike 2"

        with self.assertLogs("src.main", level="INFO"):
            result = self.handle_api.add_game(730)

        self.assertTrue(result)
        mock_get_name.assert_called_once_with(730)
        self.db.add_game.assert_called_once_with(730, "Counter-Strike 2")

    def test_rejects_existing_game(self, mock_get_name: MagicMock) -> None:
        """Game already in the DB: no Steam request, nothing stored, False."""
        self.db.game_exists.return_value = True

        with self.assertLogs("src.main", level="WARNING"):
            result = self.handle_api.add_game(730)

        self.assertFalse(result)
        mock_get_name.assert_not_called()
        self.db.add_game.assert_not_called()

    def test_rejects_unknown_steam_id(self, mock_get_name: MagicMock) -> None:
        """No name on Steam (invalid ID): nothing stored, False."""
        mock_get_name.return_value = ""

        with self.assertLogs("src.main", level="WARNING"):
            result = self.handle_api.add_game(999999999)

        self.assertFalse(result)
        self.db.add_game.assert_not_called()

    def test_checks_db_with_given_id(self, mock_get_name: MagicMock) -> None:
        """The existence check uses the requested game ID."""
        mock_get_name.return_value = "Dota 2"

        with self.assertLogs("src.main", level="INFO"):
            self.handle_api.add_game(570)

        self.db.game_exists.assert_called_once_with(570)


class TestHandleAPIRemoveGame(unittest.TestCase):
    """Tests for HandleAPI.remove_game()."""

    def setUp(self) -> None:
        """Mocked DB."""
        self.db = MagicMock()
        self.handle_api = HandleAPI(self.db)

    def test_removes_existing_game(self) -> None:
        """Existing game: removed from the DB, True."""
        self.db.game_exists.return_value = True

        with self.assertLogs("src.main", level="INFO"):
            result = self.handle_api.remove_game(730)

        self.assertTrue(result)
        self.db.remove_game.assert_called_once_with(730)

    def test_missing_game(self) -> None:
        """Game not in the DB: nothing removed, False."""
        self.db.game_exists.return_value = False

        with self.assertLogs("src.main", level="WARNING"):
            result = self.handle_api.remove_game(730)

        self.assertFalse(result)
        self.db.remove_game.assert_not_called()


class TestHandleAPIGetData(unittest.TestCase):
    """Tests for HandleAPI.get_data()."""

    def test_returns_data_from_db(self) -> None:
        """The measurements from the DB are passed on unchanged."""
        db = MagicMock()
        data = [{"time": datetime(2026, 12, 23, 12, 0, tzinfo=UTC), "player_count": 5}]
        db.get_data.return_value = data
        result = HandleAPI(db).get_data(730)
        self.assertEqual(result, data)
        db.get_data.assert_called_once_with(730)

    def test_no_data_yet(self) -> None:
        """Known game without measurements: empty list."""
        db = MagicMock()
        db.get_data.return_value = []
        self.assertEqual(HandleAPI(db).get_data(730), [])


class TestHandleAPIHealthcheck(unittest.TestCase):
    """Tests for HandleAPI.healthcheck()."""

    def test_healthy_when_db_ok(self) -> None:
        """Database reachable: True."""
        db = MagicMock()
        db.healthcheck.return_value = True
        self.assertTrue(HandleAPI(db).healthcheck())

    def test_unhealthy_when_db_down(self) -> None:
        """Database not reachable: False."""
        db = MagicMock()
        db.healthcheck.return_value = False
        self.assertFalse(HandleAPI(db).healthcheck())

    def test_asks_db_every_time(self) -> None:
        """Every health request asks the DB again (no cached result)."""
        db = MagicMock()
        db.healthcheck.side_effect = [True, False]
        handle_api = HandleAPI(db)
        self.assertTrue(handle_api.healthcheck())
        self.assertFalse(handle_api.healthcheck())
        self.assertEqual(db.healthcheck.call_count, 2)


class TestInitEnvVar(unittest.TestCase):
    """Tests for init_env_var()."""

    @patch.dict("os.environ", VALID_ENV, clear=True)
    def test_reads_all_variables(self) -> None:
        """All variables set: returned in the dict."""
        with self.assertLogs("src.main", level="INFO"):
            env_vars = init_env_var()

        self.assertEqual(env_vars["dsn"], VALID_ENV["DATABASE_URL"])
        self.assertEqual(env_vars["APP_HOST"], VALID_ENV["APP_HOST"])
        self.assertEqual(env_vars["APP_PORT"], VALID_ENV["APP_PORT"])

    def test_missing_variable_exits(self) -> None:
        """Each missing variable stops the program with exit code 1."""
        for missing in VALID_ENV:
            env = {key: value for key, value in VALID_ENV.items() if key != missing}
            with (
                self.subTest(missing=missing),
                patch.dict("os.environ", env, clear=True),
                self.assertLogs("src.main", level="ERROR"),
                self.assertRaises(SystemExit) as caught,
            ):
                init_env_var()
            self.assertEqual(caught.exception.code, 1)

    def test_blank_database_password_exits(self) -> None:
        """A DSN without a password stops the program with exit code 1."""
        passwordless_dsns = [
            "postgresql://user:@db:5432/mydb",
            "postgresql://user@db:5432/mydb",
        ]
        for dsn in passwordless_dsns:
            env = {**VALID_ENV, "DATABASE_URL": dsn}
            with (
                self.subTest(dsn=dsn),
                patch.dict("os.environ", env, clear=True),
                self.assertLogs("src.main", level="ERROR"),
                self.assertRaises(SystemExit) as caught,
            ):
                init_env_var()
            self.assertEqual(caught.exception.code, 1)


class TestInitConfig(unittest.TestCase):
    """Tests for init_config()."""

    def load(self, content: bytes) -> dict[str, Any]:
        """Run init_config() with the given config.toml content."""
        with patch("src.main.open", mock_open(read_data=content), create=True):
            return init_config()

    def assert_exits(self, content: bytes) -> None:
        """Check that this config content stops the program with exit code 1."""
        with (
            self.assertLogs("src.main", level="ERROR"),
            self.assertRaises(SystemExit) as caught,
        ):
            self.load(content)
        self.assertEqual(caught.exception.code, 1)

    def test_valid_config(self) -> None:
        """Valid file: all values are read."""
        with self.assertLogs("src.main", level="INFO"):
            config = self.load(VALID_CONFIG)

        self.assertEqual(config["update_interval"], 120)
        self.assertEqual(config["sync_target"], 60)
        self.assertEqual(config["safety_delay"], 15)
        self.assertEqual(config["games"]["default_game_id_list"], [730, 570])

    def test_missing_file_exits(self) -> None:
        """No config.toml: exit code 1."""
        with (
            patch("src.main.open", side_effect=FileNotFoundError, create=True),
            self.assertLogs("src.main", level="ERROR"),
            self.assertRaises(SystemExit) as caught,
        ):
            init_config()
        self.assertEqual(caught.exception.code, 1)

    def test_invalid_toml_exits(self) -> None:
        """Syntax error in the file: exit code 1."""
        self.assert_exits(b"update_interval = \n")

    def test_missing_setting_exits(self) -> None:
        """Each required setting is checked."""
        for key in ["update_interval", "sync_target", "safety_delay"]:
            content = b"\n".join(
                line
                for line in VALID_CONFIG.splitlines()
                if not line.startswith(key.encode())
            )
            with self.subTest(key=key):
                self.assert_exits(content)

    def test_text_instead_of_number_exits(self) -> None:
        """Setting is not an integer: exit code 1."""
        self.assert_exits(VALID_CONFIG.replace(b"= 120", b'= "120"'))

    def test_decimal_number_exits(self) -> None:
        """Setting is a float, not an integer: exit code 1."""
        self.assert_exits(VALID_CONFIG.replace(b"= 60", b"= 60.5"))

    def test_zero_exits(self) -> None:
        """Setting is 0: exit code 1."""
        self.assert_exits(VALID_CONFIG.replace(b"= 15", b"= 0"))

    def test_negative_exits(self) -> None:
        """Setting is negative: exit code 1."""
        self.assert_exits(VALID_CONFIG.replace(b"= 120", b"= -5"))


class TestHandleSigterm(unittest.TestCase):
    """Tests for handle_sigterm()."""

    def setUp(self) -> None:
        """The stop event starts cleared and is cleared again after the test."""
        main.stop_event.clear()
        self.addCleanup(main.stop_event.clear)

    def test_sets_stop_event(self) -> None:
        """SIGTERM sets the stop event."""
        handle_sigterm(signal.SIGTERM, None)
        self.assertTrue(main.stop_event.is_set())

    def test_sigint_sets_stop_event(self) -> None:
        """SIGINT (Ctrl+C) uses the same handler and also sets the event."""
        handle_sigterm(signal.SIGINT, None)
        self.assertTrue(main.stop_event.is_set())


if __name__ == "__main__":
    unittest.main()

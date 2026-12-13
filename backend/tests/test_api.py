"""Unit tests for the Flask API."""

import unittest
from unittest.mock import MagicMock

from src.api import APIApp  # type: ignore[import-not-found]


class TestAPIApp(unittest.TestCase):
    """Tests for APIApp."""

    def setUp(self) -> None:
        """Create mock callbacks and Flask test client."""
        self.get_games_callback = MagicMock()
        self.add_game_callback = MagicMock()
        self.remove_game_callback = MagicMock()
        self.get_data_callback = MagicMock()
        self.health_callback = MagicMock()

        self.api = APIApp(
            self.get_games_callback,
            self.add_game_callback,
            self.remove_game_callback,
            self.get_data_callback,
            self.health_callback,
        )

        self.client = self.api.app.test_client()

    def test_get_games_returns_tracked_games(self) -> None:
        """Test retrieving stored games."""
        self.get_games_callback.return_value = [
            {
                "game_id": 730,
                "game_name": "Counter-Strike 2",
            }
        ]

        response = self.client.get("/api/get_games")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.get_json()["data"][0]["game_name"],
            "Counter-Strike 2",
        )

        self.get_games_callback.assert_called_once_with()

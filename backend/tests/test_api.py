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

    def test_add_game_stores_valid_game(self) -> None:
        """Test adding a valid game."""
        self.add_game_callback.return_value = True

        response = self.client.post(
            "/api/add_game",
            json={"game_id": 730},
        )

        self.assertEqual(response.status_code, 201)
        self.add_game_callback.assert_called_once_with(730)

    def test_add_game_rejects_duplicate(self) -> None:
        """Test adding a game that already exists."""
        self.add_game_callback.return_value = False

        response = self.client.post(
            "/api/add_game",
            json={"game_id": 730},
        )

        self.assertEqual(response.status_code, 409)
        self.add_game_callback.assert_called_once_with(730)

    def test_add_game_requires_positive_integer_id(self) -> None:
        """Test rejecting invalid game IDs."""
        invalid_ids = [True, -1, 0, "730", None]

        for game_id in invalid_ids:
            with self.subTest(game_id=game_id):
                response = self.client.post(
                    "/api/add_game",
                    json={"game_id": game_id},
                )

                self.assertEqual(response.status_code, 400)

        self.add_game_callback.assert_not_called()

    def test_remove_game_success(self) -> None:
        """Test removing an existing game."""
        self.remove_game_callback.return_value = True

        response = self.client.delete("/api/remove_game/730")

        self.assertEqual(response.status_code, 200)
        self.remove_game_callback.assert_called_once_with(730)

    def test_remove_game_reports_missing_game(self) -> None:
        """Test removing a game that does not exist."""
        self.remove_game_callback.return_value = False

        response = self.client.delete("/api/remove_game/730")

        self.assertEqual(response.status_code, 404)
        self.remove_game_callback.assert_called_once_with(730)

    def test_get_data_returns_player_counts(self) -> None:
        """Test retrieving stored player count data."""
        self.get_data_callback.return_value = [
            {
                "time": "2026-12-13T14:30:00",
                "player_count": 5000,
            }
        ]

        response = self.client.get("/api/get_data/730")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.get_json()["data"][0]["player_count"],
            5000,
        )

        self.get_data_callback.assert_called_once_with(730)

    def test_health_success(self) -> None:
        """Test successful health check."""
        self.health_callback.return_value = True

        response = self.client.get("/api/health")

        self.assertEqual(response.status_code, 200)
        self.health_callback.assert_called_once_with()

    def test_health_failure(self) -> None:
        """Test failed health check."""
        self.health_callback.return_value = False

        response = self.client.get("/api/health")

        self.assertEqual(response.status_code, 503)
        self.health_callback.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()

"""Unit tests for the backend API client."""

import unittest
from unittest.mock import MagicMock, patch

import requests

from api_client import APIClient, BackendError  # type: ignore[import-not-found]


def make_response(payload: object, status_code: int = 200) -> MagicMock:
    """Create a fake requests.Response."""
    response = MagicMock()
    response.status_code = status_code
    response.ok = status_code < 400
    response.json.return_value = payload
    return response


class TestAPIClient(unittest.TestCase):
    """Tests for APIClient."""

    def setUp(self) -> None:
        """Create a client with a trailing slash in the URL."""
        self.client = APIClient("http://backend:5000/", timeout=2.0)

    @patch("api_client.requests.get")
    def test_get_games_returns_data(self, mock_get: MagicMock) -> None:
        """Test that get_games calls the right URL and returns the list."""
        games = [{"game_id": 730, "game_name": "Counter-Strike 2"}]
        mock_get.return_value = make_response({"status": "success", "data": games})

        self.assertEqual(self.client.get_games(), games)
        mock_get.assert_called_once_with(
            "http://backend:5000/api/get_games", timeout=2.0
        )

    @patch("api_client.requests.get")
    def test_get_data_returns_data(self, mock_get: MagicMock) -> None:
        """Test that get_data returns the player count list."""
        data = [{"time": "Mon, 14 Dec 2026 10:00:00 GMT", "player_count": 100}]
        mock_get.return_value = make_response({"status": "success", "data": data})

        self.assertEqual(self.client.get_data(730), data)
        mock_get.assert_called_once_with(
            "http://backend:5000/api/get_data/730", timeout=2.0
        )

    @patch("api_client.requests.get")
    def test_add_game_error_is_raised(self, mock_get: MagicMock) -> None:
        """Test that backend errors keep message and status code."""
        mock_get.return_value = make_response(
            {"status": "error", "message": "Game could not be added"}, 409
        )

        with self.assertRaises(BackendError) as ctx:
            self.client.add_game(730)

        self.assertEqual(ctx.exception.status_code, 409)
        self.assertEqual(ctx.exception.message, "Game could not be added")

    @patch("api_client.requests.get")
    def test_remove_game_calls_endpoint(self, mock_get: MagicMock) -> None:
        """Test that remove_game calls the remove endpoint."""
        mock_get.return_value = make_response({"status": "success"})

        self.client.remove_game(730)

        mock_get.assert_called_once_with(
            "http://backend:5000/api/remove_game/730", timeout=2.0
        )

    @patch("api_client.requests.get")
    def test_unreachable_backend_raises(self, mock_get: MagicMock) -> None:
        """Test that connection errors become a 502 BackendError."""
        mock_get.side_effect = requests.ConnectionError()

        with self.assertRaises(BackendError) as ctx:
            self.client.get_games()

        self.assertEqual(ctx.exception.status_code, 502)

    @patch("api_client.requests.get")
    def test_is_healthy(self, mock_get: MagicMock) -> None:
        """Test health check for healthy and unhealthy backend."""
        mock_get.return_value = make_response({"status": "success"})
        self.assertTrue(self.client.is_healthy())

        mock_get.return_value = make_response({"status": "error"}, 503)
        self.assertFalse(self.client.is_healthy())


if __name__ == "__main__":
    unittest.main()

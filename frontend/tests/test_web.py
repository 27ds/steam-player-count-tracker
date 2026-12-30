"""Unit tests for the frontend Flask app."""

import unittest
from unittest.mock import MagicMock

from api_client import BackendError  # type: ignore[import-not-found]
from web import WebApp  # type: ignore[import-not-found]


class TestWebApp(unittest.TestCase):
    """Tests for WebApp."""

    def setUp(self) -> None:
        """Create a mocked API client and Flask test client."""
        self.api_client = MagicMock()
        self.web = WebApp(self.api_client)
        self.client = self.web.app.test_client()

    def test_index_renders_dashboard(self) -> None:
        """Test that the dashboard page is served."""
        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Steam Player Count Tracker", response.data)

    def test_get_games_proxies_backend(self) -> None:
        """Test that the game list is forwarded."""
        self.api_client.get_games.return_value = [
            {"game_id": 730, "game_name": "Counter-Strike 2"}
        ]

        response = self.client.get("/data/games")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["data"][0]["game_id"], 730)

    def test_get_data_proxies_backend(self) -> None:
        """Test that the player count data is forwarded."""
        self.api_client.get_data.return_value = [{"time": "t", "player_count": 5}]

        response = self.client.get("/data/games/730")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["data"][0]["player_count"], 5)
        self.api_client.get_data.assert_called_once_with(730)

    def test_add_game_uses_post(self) -> None:
        """Test adding a game."""
        self.api_client.add_game.return_value = {"status": "success"}

        response = self.client.post("/data/games/730")

        self.assertEqual(response.status_code, 201)
        self.api_client.add_game.assert_called_once_with(730)

    def test_remove_game_uses_delete(self) -> None:
        """Test removing a game."""
        self.api_client.remove_game.return_value = {"status": "success"}

        response = self.client.delete("/data/games/730")

        self.assertEqual(response.status_code, 200)
        self.api_client.remove_game.assert_called_once_with(730)

    def test_backend_error_is_forwarded(self) -> None:
        """Test that backend errors are returned as JSON with status code."""
        self.api_client.remove_game.side_effect = BackendError("Game not found", 404)

        response = self.client.delete("/data/games/1")

        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.get_json()["message"], "Game not found")

    def test_health_reports_backend_state(self) -> None:
        """Test the health endpoint."""
        self.api_client.is_healthy.return_value = True
        self.assertEqual(self.client.get("/health").status_code, 200)

        self.api_client.is_healthy.return_value = False
        self.assertEqual(self.client.get("/health").status_code, 503)


class TestChartScript(unittest.TestCase):
    """Tests for the chart settings in static/app.js.

    The chart is drawn in the browser by JavaScript, so these tests cannot
    run it. They check that the served script still contains the settings
    that keep gaps in the data visible and show the whole selected timeframe.
    """

    def setUp(self) -> None:
        """Load app.js through the Flask app, like the browser does."""
        client = WebApp(MagicMock()).app.test_client()
        response = client.get("/static/app.js")
        self.status_code = response.status_code
        self.script = response.get_data(as_text=True)
        response.close()

    def test_script_is_served(self) -> None:
        """The browser can load app.js."""
        self.assertEqual(self.status_code, 200)

    def test_gap_limit_is_one_hour(self) -> None:
        """Measurements more than 1 hour apart count as a gap."""
        self.assertIn("const MAX_GAP_MS = 60 * 60 * 1000;", self.script)

    def test_chart_does_not_connect_gaps(self) -> None:
        """The line is not drawn across a gap (Chart.js spanGaps)."""
        self.assertIn("spanGaps: MAX_GAP_MS", self.script)

    def test_isolated_points_are_shown(self) -> None:
        """A single measurement between two gaps is drawn as a dot."""
        self.assertIn("function isIsolated(", self.script)
        self.assertIn("isIsolated(ctx.dataset.data, ctx.dataIndex)", self.script)

    def test_axis_shows_whole_timeframe(self) -> None:
        """With 24h / 7 days / 30 days the x-axis spans the whole timeframe."""
        self.assertIn("function xAxisRange(", self.script)
        self.assertIn("if (range) return { min: now - range, max: now };", self.script)

    def test_chart_uses_selected_timeframe(self) -> None:
        """The chart takes its x-axis limits from the selected timeframe."""
        self.assertIn("xAxisRange(data, state.range, Date.now())", self.script)


if __name__ == "__main__":
    unittest.main()

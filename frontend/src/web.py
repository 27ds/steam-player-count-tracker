"""Flask web app that serves the dashboard and proxies the backend API."""

from flask import Flask, Response, jsonify, render_template

from api_client import APIClient, BackendError


class WebApp:
    """Frontend web application.

    The browser only talks to this app. Every /data/* route forwards the
    request to the backend via APIClient, so the backend does not need CORS
    and its address stays internal.

    Args:
        client: Client for the backend API.
    """

    def __init__(self, client: APIClient) -> None:
        self.app = Flask(__name__)
        self._client = client

        self.app.add_url_rule("/", "index", self.index, methods=["GET"])
        self.app.add_url_rule("/health", "health", self.health, methods=["GET"])
        self.app.add_url_rule(
            "/data/games", "get_games", self.get_games, methods=["GET"]
        )
        self.app.add_url_rule(
            "/data/games/<int:game_id>",
            "get_data",
            self.get_data,
            methods=["GET"],
        )
        self.app.add_url_rule(
            "/data/games/<int:game_id>",
            "add_game",
            self.add_game,
            methods=["POST"],
        )
        self.app.add_url_rule(
            "/data/games/<int:game_id>",
            "remove_game",
            self.remove_game,
            methods=["DELETE"],
        )
        self.app.register_error_handler(BackendError, self.handle_backend_error)

    def index(self) -> str:
        """Render the dashboard page."""
        return render_template("index.html")

    def health(self) -> tuple[Response, int]:
        """Report frontend and backend health."""
        backend_ok = self._client.is_healthy()
        return jsonify(
            {
                "status": "success" if backend_ok else "error",
                "backend": "healthy" if backend_ok else "unhealthy",
            }
        ), 200 if backend_ok else 503

    def get_games(self) -> tuple[Response, int]:
        """Return all tracked games."""
        return jsonify({"status": "success", "data": self._client.get_games()}), 200

    def get_data(self, game_id: int) -> tuple[Response, int]:
        """Return the player count history of a game."""
        return jsonify(
            {
                "status": "success",
                "game_id": game_id,
                "data": self._client.get_data(game_id),
            }
        ), 200

    def add_game(self, game_id: int) -> tuple[Response, int]:
        """Start tracking a game."""
        return jsonify(self._client.add_game(game_id)), 201

    def remove_game(self, game_id: int) -> tuple[Response, int]:
        """Stop tracking a game."""
        return jsonify(self._client.remove_game(game_id)), 200

    def handle_backend_error(self, error: BackendError) -> tuple[Response, int]:
        """Convert backend errors into JSON responses."""
        return jsonify(
            {"status": "error", "message": error.message}
        ), error.status_code

#!/usr/bin/env python3
"""Flask API for Steam Player Count Tracker."""

from collections.abc import Callable
from datetime import datetime

from flask import Flask, Response, jsonify, request

# Callback definitions for main.py
GetGamesHandler = Callable[[], list[dict[str, int | str]]]
AddGameHandler = Callable[[int], bool]
RemoveGameHandler = Callable[[int], bool]
GetDataHandler = Callable[[int], list[dict[str, datetime | int]]]
HealthHandler = Callable[[], bool]


class APIApp:
    """Flask API application."""

    def __init__(
        self,
        on_get_games: GetGamesHandler,
        on_add_game: AddGameHandler,
        on_remove_game: RemoveGameHandler,
        on_get_data: GetDataHandler,
        on_health: HealthHandler,
    ) -> None:

        self.app = Flask(__name__)

        # Callbacks from main.py
        self._on_get_games = on_get_games
        self._on_add_game = on_add_game
        self._on_remove_game = on_remove_game
        self._on_get_data = on_get_data
        self._on_health = on_health

        # API routes
        self.app.add_url_rule(
            "/api/get_games",
            "get_games",
            self.get_games,
            methods=["GET"],
        )

        self.app.add_url_rule(
            "/api/add_game",
            "add_game",
            self.add_game,
            methods=["POST"],
        )

        self.app.add_url_rule(
            "/api/remove_game/<int:game_id>",
            "remove_game",
            self.remove_game,
            methods=["DELETE"],
        )

        self.app.add_url_rule(
            "/api/get_data/<int:game_id>",
            "get_data",
            self.get_data,
            methods=["GET"],
        )

        self.app.add_url_rule(
            "/api/health",
            "health",
            self.health,
            methods=["GET"],
        )

    def get_games(self) -> tuple[Response, int]:
        """Return all stored games."""
        games = self._on_get_games()

        return jsonify(
            {
                "status": "success",
                "data": games,
            }
        ), 200

    def add_game(self) -> tuple[Response, int]:
        """Add a new game."""
        data = request.get_json(silent=True)

        if not isinstance(data, dict) or type(data.get("game_id")) is not int:
            return jsonify(
                {
                    "status": "error",
                    "message": "Valid game_id is required",
                }
            ), 400

        game_id = data["game_id"]

        if game_id <= 0:
            return jsonify(
                {
                    "status": "error",
                    "message": "game_id must be positive",
                }
            ), 400

        success = self._on_add_game(game_id)

        if not success:
            return jsonify(
                {
                    "status": "error",
                    "message": "Game could not be added",
                }
            ), 409

        return jsonify(
            {
                "status": "success",
                "message": "Game added successfully",
                "game_id": game_id,
            }
        ), 201

    def remove_game(self, game_id: int) -> tuple[Response, int]:
        """Remove a game."""
        success = self._on_remove_game(game_id)

        if not success:
            return jsonify(
                {
                    "status": "error",
                    "message": "Game not found",
                    "game_id": game_id,
                }
            ), 404

        return jsonify(
            {
                "status": "success",
                "message": "Game removed successfully",
                "game_id": game_id,
            }
        ), 200

    def get_data(self, game_id: int) -> tuple[Response, int]:
        """Return stored player count data."""
        data = self._on_get_data(game_id)

        return jsonify(
            {
                "status": "success",
                "game_id": game_id,
                "data": data,
            }
        ), 200

    def health(self) -> tuple[Response, int]:
        """Check application health."""
        healthy = self._on_health()

        if not healthy:
            return jsonify(
                {
                    "status": "error",
                    "message": "Application is unhealthy",
                }
            ), 503

        return jsonify(
            {
                "status": "success",
                "message": "Application is healthy",
            }
        ), 200

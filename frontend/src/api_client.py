"""HTTP client for the Steam Player Count Tracker backend API."""

import logging
from typing import Any

import requests

logger = logging.getLogger(__name__)

JSONDict = dict[str, Any]


class BackendError(Exception):
    """Raised when the backend is unreachable or answers with an error.

    Attributes:
        message: Human readable error message.
        status_code: HTTP status code to forward to the browser.
    """

    def __init__(self, message: str, status_code: int = 502) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class APIClient:
    """Wraps all endpoints of backend/src/api.py.

    Args:
        base_url: Base URL of the backend, e.g. "http://localhost:5000".
        timeout: Timeout in seconds for every request.
    """

    def __init__(self, base_url: str, timeout: float = 5.0) -> None:
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout

    def _request(self, path: str) -> JSONDict:
        """Send a GET request to the backend and return the JSON payload.

        Args:
            path: Path below /api/, e.g. "get_games".

        Returns:
            JSONDict: The decoded JSON body.

        Raises:
            BackendError: If the backend is unreachable or returns an error.
        """
        url = f"{self._base_url}/api/{path}"
        try:
            response = requests.get(url, timeout=self._timeout)
        except requests.RequestException as e:
            logger.error("Backend request %s failed: %s", url, e)
            raise BackendError("Backend is not reachable") from e

        try:
            payload: object = response.json()
        except ValueError as e:
            logger.error("Backend returned invalid JSON for %s", url)
            raise BackendError("Backend returned an invalid response") from e

        if not isinstance(payload, dict):
            raise BackendError("Backend returned an invalid response")

        result: JSONDict = payload
        if not response.ok:
            message = str(result.get("message", "Backend error"))
            raise BackendError(message, response.status_code)

        return result

    def get_games(self) -> list[JSONDict]:
        """Return all tracked games.

        Returns:
            list[JSONDict]: [{"game_id": int, "game_name": str}, ...]
        """
        data: list[JSONDict] = self._request("get_games").get("data", [])
        return data

    def get_data(self, game_id: int) -> list[JSONDict]:
        """Return all stored player counts of a game.

        Args:
            game_id: Steam app ID.

        Returns:
            list[JSONDict]: [{"time": str, "player_count": int}, ...]
        """
        data: list[JSONDict] = self._request(f"get_data/{game_id}").get("data", [])
        return data

    def add_game(self, game_id: int) -> JSONDict:
        """Start tracking a game.

        Args:
            game_id: Steam app ID.

        Returns:
            JSONDict: Backend response.
        """
        return self._request(f"add_game/{game_id}")

    def remove_game(self, game_id: int) -> JSONDict:
        """Stop tracking a game and delete its data.

        Args:
            game_id: Steam app ID.

        Returns:
            JSONDict: Backend response.
        """
        return self._request(f"remove_game/{game_id}")

    def is_healthy(self) -> bool:
        """Check whether the backend reports itself as healthy.

        Returns:
            bool: True if the backend is reachable and healthy.
        """
        try:
            self._request("health")
        except BackendError:
            return False
        return True

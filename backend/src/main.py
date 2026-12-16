#!/usr/bin/env python3
"""Application main file of Steam Player Count Tracker."""

import logging
import signal
import threading
import tomllib
from datetime import UTC, datetime
from pathlib import Path
from types import FrameType

from api import APIApp
from db_client import DBClient
from steam_client import SteamClient

logger = logging.getLogger(__name__)
stop_event = threading.Event()


def game_exists(db: DBClient, game_id: int) -> bool:
    """Placeholder to do in db_client."""
    stored_games = get_stored_game_ids(db)
    return game_id in stored_games


def handle_sigterm(_signum: int, _frame: FrameType | None) -> None:
    """Set stop_event to exit while loop."""
    stop_event.set()


def get_stored_game_ids(db: DBClient) -> list[int]:
    """Get all game_ids from the DB.

    Args:
        db: db_client instance.

    Returns:
        list[int]: A list with game_ids.

    """
    stored_games: list[int] = []
    for game in db.get_games():
        stored_games.append(int(game["game_id"]))
    return stored_games


def worker_data_updater(db: DBClient, interval_seconds: int) -> None:
    """Run at an interval to get player data and add it to the DB.

    Args:
        db: db_client instance.
        interval_seconds: Time in which the data should be updated.
    """
    logger.info("Start cron job to add data every %s s.", interval_seconds)
    while not stop_event.is_set():
        stored_games_ids = get_stored_game_ids(db)

        # Use same timestamp to avoid different columns
        time_stamp = datetime.now(UTC)
        for game_id in stored_games_ids:
            current_player_count = SteamClient.get_current_player_count(game_id)
            db.add_data(game_id, current_player_count, time_stamp)

            # 1s timeout to avoid "HTTP 429 (Too Many Requests)"
            if stop_event.wait(timeout=1):
                break

        logger.info("Updated %s games.", len(stored_games_ids))

        if stop_event.wait(timeout=interval_seconds):
            break


class HandleAPI:
    """Callback functions from API."""

    def __init__(self, db: DBClient) -> None:
        self.db = db

    def get_games(self) -> list[dict[str, int | str]]:
        """Read DB and return the data to API.

        Returns:
            list[dict]: [{game_id, game_name}]
        """
        return self.db.get_games()

    def add_game(self, game_id: int) -> bool:
        """Add a new game with name to DB.

        Args:
            game_id: ID of the game to add.

        Returns:
            bool: status if the operation succeeded.
        """
        if game_exists(self.db, game_id):
            logger.warning("Game %s is already in db.", game_id)
            return False

        game_name: str = SteamClient.get_game_name(game_id)
        if not game_name:
            logger.warning("Game %s not found in Steam, game therefore not added",
            game_id)
            return False
        self.db.add_game(game_id, game_name)
        logger.info("Added Game %s: %s to db.", game_id, game_name)
        return True

    def remove_game(self, game_id: int) -> bool:
        """Remove a game from the DB.

        Args:
            db: db_client instance.
            game_id: ID of the game to remove.

        Returns:
            bool: status if the operation succeeded.
        """
        if not game_exists(self.db, game_id):
            logger.warning("Game %s is already removed from db.", game_id)
            return False

        self.db.remove_game(game_id)
        logger.info("Removed Game %s from DB.", game_id)
        return True

    def get_data(self, game_id: int) -> list[dict[str, datetime | int]]:
        """Get stored data for a game from the DB.

        Args:
            db: db_client instance.
            game_id: ID of the game to fetch data for.

        Returns:
            list[dict[str, datetime | int]]: Stored game data records.
        """
        return self.db.get_data(game_id)

    def health_check(self) -> bool:
        """Try to read DB for health check.

        Returns:
            bool: status if the database answers.
        """
        healthy = self.db.healthcheck()
        if not healthy:
            logger.warning("Health check failed: database not reachable")
        return healthy


def main() -> None:
    """Initialize program."""
    signal.signal(signal.SIGTERM, handle_sigterm)
    signal.signal(signal.SIGINT, handle_sigterm)

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    logger.info("Start Steam Player Count Tracker")

    script_dir = Path(__file__).resolve().parent
    config_path = script_dir.parent / "config.toml"

    with open(config_path, "rb") as config_file:
        config = tomllib.load(config_file)
    logger.info("Read Config")

    db = DBClient()
    logger.info("DB connected")

    handle_api = HandleAPI(db)

    api = APIApp(
        handle_api.get_games,
        handle_api.add_game,
        handle_api.remove_game,
        handle_api.get_data,
        handle_api.health_check,
    )

    logger.info("API initialized")

    if config["games"]["init_default_list"]:
        logger.info("load_default_games")

        for game_id in config["games"]["default_game_id_list"]:
            handle_api.add_game(game_id)
        logger.info(
            "Successfully added %s games", len(config["games"]["default_game_id_list"])
        )

    threading.Thread(
        target=worker_data_updater,
        args=(
            db,
            config["update_intervall"],
        ),
        daemon=True,
    ).start()

    logger.info("Starting websocket")
    # bound inside container to port 8000
    api.app.run(host="0.0.0.0", port=8000, debug=True)  # noqa: S104


if __name__ == "__main__":
    main()

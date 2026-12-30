#!/usr/bin/env python3
"""Application main file of Steam Player Count Tracker."""

import logging
import os
import signal
import sys
import threading
import tomllib
from datetime import datetime
from pathlib import Path
from types import FrameType
from typing import Any
from urllib.parse import urlparse

from werkzeug.serving import make_server

from api import APIApp
from data_grabber import DataGrabber
from db_client import DBClient
from steam_client import SteamClient

logger = logging.getLogger(__name__)
stop_event = threading.Event()


def handle_sigterm(_signum: int, _frame: FrameType | None) -> None:
    """Set stop_event to exit while loop."""
    stop_event.set()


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
        if self.db.game_exists(game_id):
            logger.warning("Game %s is already in db.", game_id)
            return False

        game_name: str = SteamClient.get_game_name(game_id)
        if not game_name:
            logger.warning(
                "Game %s not found in Steam, game therefore not added", game_id
            )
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
        if not self.db.game_exists(game_id):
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

    def healthcheck(self) -> bool:
        """Try to read DB for health check.

        Returns:
            bool: status if the program is healthy.
        """
        return self.db.healthcheck()


def init_env_var() -> dict[str, str | None]:
    """Init environment variable.

    Returns:
        env_vars: dict with all environment variables.
    """
    env_vars = {}  # as dict for later expansion e.g. api key, etc.
    env_vars["dsn"] = os.environ.get("DATABASE_URL")
    env_vars["APP_HOST"] = os.environ.get("APP_HOST")
    env_vars["APP_PORT"] = os.environ.get("APP_PORT")
    if None in env_vars.values():
        logger.error("Environment variables not set! (Look at readme for help.)")
        sys.exit(1)
    parsed_dsn = urlparse(str(env_vars["dsn"]))
    if not parsed_dsn.password:
        logger.error(
            "Database password is not set! "
            "Set POSTGRES_PASSWORD in backend/.env (look at readme for help.)"
        )
        sys.exit(1)
    logger.info("Environment variables loaded")
    return env_vars


def init_config() -> dict[str, Any]:
    """Load the config.

    Returns:
        config: dict mit den Parametern aus config.toml
    """
    script_dir = Path(__file__).resolve().parent
    config_path = script_dir.parent / "config.toml"

    try:
        with open(config_path, "rb") as config_file:
            config = tomllib.load(config_file)
        logger.info("Read Config")
    except FileNotFoundError:
        logger.error("Config couldn't be found.")
        sys.exit(1)
    except tomllib.TOMLDecodeError:
        logger.error("Config has a format error.")
        sys.exit(1)

    for key in ["update_interval", "sync_target", "safety_delay"]:
        value = config.get(key)
        if value is None:
            logger.error(
                "Config setting '%s' is missing! (Look at readme for help.)", key
            )
            sys.exit(1)
        if not isinstance(value, int):
            logger.error("Config setting '%s' must be an integer!", key)
            sys.exit(1)
        if value <= 0:
            logger.error("Config setting '%s' must be greater than 0!", key)
            sys.exit(1)

    logger.info("Config successfully loaded.")

    return config


def main() -> None:
    """Initialize program."""
    signal.signal(signal.SIGTERM, handle_sigterm)
    signal.signal(signal.SIGINT, handle_sigterm)

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    logger.info("Start Steam Player Count Tracker")

    env_vars: dict = init_env_var()
    config: dict = init_config()

    db = DBClient(env_vars)
    logger.info("DB connected")

    handle_api = HandleAPI(db)

    api = APIApp(
        handle_api.get_games,
        handle_api.add_game,
        handle_api.remove_game,
        handle_api.get_data,
        handle_api.healthcheck,
    )

    logger.info("API initialized")

    if config["games"]["init_default_list"]:
        logger.info("load_default_games")

        for game_id in config["games"]["default_game_id_list"]:
            handle_api.add_game(game_id)
        logger.info(
            "Successfully added %s games", len(config["games"]["default_game_id_list"])
        )

    data_grabber = DataGrabber(
        stop_event,
        db,
        config["update_interval"],
        config["sync_target"],
        config["safety_delay"],
    )
    data_grabber.start()

    logger.info("Starting websocket")
    server = make_server(
        env_vars["APP_HOST"], env_vars["APP_PORT"], api.app, threaded=True
    )
    serve_thread = threading.Thread(target=server.serve_forever, daemon=True)
    serve_thread.start()

    try:
        while not stop_event.is_set():
            stop_event.wait(timeout=0.5)
    finally:
        server.shutdown()
        server.server_close()
        serve_thread.join(timeout=5.0)


if __name__ == "__main__":
    main()

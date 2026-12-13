#!/usr/bin/env python3
<<<<<<< Updated upstream

# import threading - not used yet, but will be used in the future
import logging
import time
# from datetime import datetime

# import api - not used yet, but will be used in the future for the provider class
import db_client
import steam_client


logger = logging.getLogger(__name__)
INTERVAL_SECONDS: int = 300


class DataGetter:  # Thread 1 -> SteamClient -> DBClient (or PlayerCountCollector)
    # fetches player counts all 5 minutes
=======
"""Steam Player Count Tracker: Manager.

Collects the current player counts of all tracked Steam games every five
minutes in a background thread and serves the stored data via the API
in the main thread.
"""

import logging
import signal
import sys
import threading
import time
import types
from datetime import UTC, datetime

import psycopg

import api
import db_client
import init_db_for_dev
import steam_client

logger = logging.getLogger(__name__)

# Time of one cycle (5 minutes).
INTERVAL_SECONDS: int = 300
# Part of the interval used to spread the Steam requests of one round.
REQUEST_BUDGET_SECONDS: float = 120.0
# Limits for the pause between two Steam requests (protects the rate limit).
MIN_DELAY_SECONDS: float = 0.5
MAX_DELAY_SECONDS: float = 2.0
# How long to wait for the collector thread on shutdown (Docker kills after 10 s).
SHUTDOWN_TIMEOUT_SECONDS: float = 10.0
# Startup: how often and how long to wait for the database container.
DB_CONNECT_ATTEMPTS: int = 10
DB_CONNECT_DELAY_SECONDS: float = 3.0


def delay_between_requests(game_count: int) -> float:
    """Spread the Steam requests over the budget, within limits.

    Args:
        game_count: How many games are fetched in one round.

    Returns:
        Seconds to wait between two requests.
    """
    ideal = REQUEST_BUDGET_SECONDS / max(1, game_count)
    return min(MAX_DELAY_SECONDS, max(MIN_DELAY_SECONDS, ideal))


class DataCollector:
    """Collects player counts from Steam and stores them (runs in thread 1).

    Attributes:
        steam: Client for the Steam API.
        db: Client for the database.
        interval_seconds: Time between the start of two rounds.
        stop_event: Set by stop(); ends run() and interrupts every wait.
    """
>>>>>>> Stashed changes

    def __init__(
        self,
        steam: steam_client.SteamClient,
        db: db_client.DBClient,
        interval_seconds: int,
    ) -> None:
<<<<<<< Updated upstream
        self.steam = steam  # info: passed in from main to be handed from both classes
        self.db = db
        self.interval_seconds = interval_seconds

    def fetch_count_and_time_once(self) -> None:  # Data all 5 minutes
        # timestamp = datetime.now() - missed in db
        for game in self.db.get_games():
            game_id = int(game["game_id"])
            player_count = self.steam.get_current_player(game_id)
            if player_count == -1:
                continue
            self.db.add_data(game_id, player_count)
            # self.db.timestamp = timestamp - missed in db

    def load_game_names(self) -> None:
        for game in self.db.get_games():
            game_id = int(game["game_id"])
            self.db.add_game(game_id, self.steam.get_game_name(game_id))

    def run(self) -> None:  # info: 5 min cycle
        while True:
            start = time.monotonic()
            try:
                self.fetch_count_and_time_once()
            except Exception:
                logger.exception("Error while fetching player counts")
            duration = time.monotonic() - start
            time.sleep(max(0, self.interval_seconds - duration))  # TODO write error


def main() -> None:
    logging.basicConfig(level=logging.INFO)

    steam = steam_client.SteamClient()
    db = db_client.DBClient()

    getter = DataGetter(steam, db, INTERVAL_SECONDS)
    # provider = ...#TODO - not implemented yet, but will be used in the future for the provider class

    getter.load_game_names()

    # threading
=======
        self.steam = steam
        self.db = db
        self.interval_seconds = interval_seconds
        self.stop_event = threading.Event()

    def load_start_games(self, start_game_ids: list[int]) -> None:
        """Add every game of the start list with its Steam name (once at startup).

        Games that are already in the database are skipped, so a restart
        sends no Steam requests for them.

        Args:
            start_game_ids: Steam App IDs of the games to track.
        """
        known_ids = {int(game["game_id"]) for game in self.db.get_games()}
        for game_id in start_game_ids:
            if game_id in known_ids:
                continue
            game_name = self.steam.get_game_name(game_id)
            if not game_name:  # invalid ID or Steam not reachable
                logger.warning("Skipping game %s: no name found on Steam", game_id)
                continue
            self.db.add_game(game_id, game_name)
            logger.info("Added game %s (%s)", game_id, game_name)

    def fetch_counts_once(self) -> None:
        """Fetch the current player count of every game once and save it.

        All counts of one round share the same timestamp. An error for one
        game is logged and the round continues with the next game.
        """
        timestamp = datetime.now(UTC)
        games = self.db.get_games()
        if not games:
            logger.warning("No games in the database, nothing to collect")
            return
        delay = delay_between_requests(len(games))
        for index, game in enumerate(games):
            # Wait only BETWEEN two requests; stop() ends the round at once.
            if index > 0 and self.stop_event.wait(delay):
                break
            game_id = int(game["game_id"])
            try:
                player_count = self.steam.get_current_player_count(game_id)
                if player_count == -1:  # the Steam client signals errors with -1
                    logger.warning("No player count for game %s, skipped", game_id)
                else:
                    self.db.add_data(game_id, player_count, timestamp)
            except Exception:
                logger.exception("Error while handling game %s", game_id)

    def run(self) -> None:
        """Start a round every interval_seconds until stop is called.

        Errors in a round are logged and never end the loop, so the thread
        keeps collecting.
        """
        while not self.stop_event.is_set():
            start = time.monotonic()
            try:
                self.fetch_counts_once()
            except Exception:
                logger.exception("Error while fetching player counts")
            duration = time.monotonic() - start
            if duration > self.interval_seconds:
                logger.warning(
                    "Round took %.0f s, longer than the interval of %s s",
                    duration,
                    self.interval_seconds,
                )
            # Wait for the rest of the interval (or less, if stop is called).
            self.stop_event.wait(max(0, self.interval_seconds - duration))
        logger.info("Collector stopped")

    def stop(self) -> None:
        """Ask the collector to stop; run ends at its next check."""
        self.stop_event.set()


class GameNotFoundError(Exception):
    """Raised when no game with the requested name exists."""


class ApiConnector:
    """Looks up the stored player counts for API requests.

    Attributes:
        db: Client for the database.
    """

    def __init__(self, db: db_client.DBClient) -> None:
        self.db = db

    def get_game_data(self, game_name: str) -> list[dict[str, datetime | int]]:
        """Return all stored player counts and timestamps of one game.

        The name is matched ignoring upper/lower case and surrounding spaces.

        Args:
            game_name: The game name entered by the API user.

        Returns:
            All measurements of the game; empty if none are stored yet.

        Raises:
            GameNotFoundError: If no game has this name.
        """
        wanted = game_name.strip().lower()
        if not wanted:
            raise GameNotFoundError(game_name)
        for game in self.db.get_games():
            if str(game["game_name"]).strip().lower() == wanted:
                return self.db.get_data(int(game["game_id"]))
        raise GameNotFoundError(game_name)


def wait_for_db(db: db_client.DBClient) -> bool:
    """Wait until the database answers: it may start slower than this app.

    Args:
        db: Client for the database.

    Returns:
        True as soon as the database answers, False after all attempts failed.
    """
    for attempt in range(1, DB_CONNECT_ATTEMPTS + 1):
        try:
            db.get_games()
        except psycopg.OperationalError:
            logger.warning(
                "Database not reachable (attempt %s/%s), retrying in %s s",
                attempt,
                DB_CONNECT_ATTEMPTS,
                DB_CONNECT_DELAY_SECONDS,
            )
            time.sleep(DB_CONNECT_DELAY_SECONDS)
        else:
            return True
    return False


def main() -> None:
    """Create all parts, connect them and run the application until stopped."""
    logging.basicConfig(level=logging.INFO)

    # Shared clients: created once, passed to every part that needs them.
    steam = steam_client.SteamClient()
    db = db_client.DBClient()

    if not wait_for_db(db):
        logger.error("Database not reachable, giving up")
        sys.exit(1)

    collector = DataCollector(steam, db, INTERVAL_SECONDS)
    connector = ApiConnector(db)
    app = api.APIApp(connector)

    # Called by Python on Ctrl+C (SIGINT) and docker stop (SIGTERM).
    def handle_stop_signal(signum: int, _frame: types.FrameType | None) -> None:
        logger.info("Received %s, shutting down", signal.Signals(signum).name)
        collector.stop()

    # Stop by Ctrl+C.
    signal.signal(signal.SIGINT, handle_stop_signal)
    # Stop by Docker Stop.
    signal.signal(signal.SIGTERM, handle_stop_signal)

    collector.load_start_games(init_db_for_dev.GAME_ID_LIST)

    # Thread 1: collector in the background. daemon=True: it can never keep
    # the program alive on its own.
    collector_thread = threading.Thread(
        target=collector.run, name="collector", daemon=True
    )
    collector_thread.start()

    # Main thread: the API. app.run blocks until the API stops.
    try:
        app.run()
    finally:
        # However the API ended, stop the collector and wait for it.
        collector.stop()
        collector_thread.join(timeout=SHUTDOWN_TIMEOUT_SECONDS)
        if collector_thread.is_alive():
            logger.warning(
                "Collector did not stop within %s s", SHUTDOWN_TIMEOUT_SECONDS
            )
        logger.info("Shutdown complete")
>>>>>>> Stashed changes


if __name__ == "__main__":
    main()
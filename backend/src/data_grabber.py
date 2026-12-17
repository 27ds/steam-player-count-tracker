"""Logic for getting data."""

import logging
import threading
import time
from datetime import UTC, datetime

from db_client import DBClient
from steam_client import SteamClient

logger = logging.getLogger(__name__)


class DataGrabber:
    """Start a thread which gets data from Steam API in an interval.

    Args:
        update_intervall: Time between updates.
    """

    def __init__(
        self,
        stop_event: threading.Event,
        db: DBClient,
        update_intervall: int,
        sync_target: int = 60,
        seafti_delay: int = 15,
    ) -> None:
        self._db = db
        self.stop_event = stop_event
        self.update_intervall: int = update_intervall
        self.sync_target = sync_target
        self.seafti_delay = seafti_delay  # Wait time after the API calls

    def _time_sync(self) -> None:
        """Wait for the correct time to start.

        e.g. sync_target = 60 means the timer starts at full minute.
        or sync_target = 60*5 with 5 min update_intervall gets data at
        17:00, 17:05, 17:10, ...
        """
        now = time.time()
        sync_delay = self.sync_target - (now % self.sync_target)

        logger.info("Wait %s for time sync", int(sync_delay))
        if not self.stop_event.wait(timeout=sync_delay):
            logger.info(
                "Data grabber started at %s", datetime.now(UTC).strftime("%H:%M:%S")
            )

    def _get_stored_game_ids(self) -> list[int]:
        """Get all game_ids from the DB.

        Args:
            db: db_client instance.

        Returns:
            list[int]: A list with game_ids.

        """
        stored_games: list[int] = []
        for game in self._db.get_games():
            stored_games.append(int(game["game_id"]))
        return stored_games

    def _update_game_counts(self) -> None:
        """Get player count from API for each game and update DB."""
        # Use same timestamp to avoid different columns
        time_stamp = datetime.now(UTC)

        stored_games_ids = self._get_stored_game_ids()
        for game_id in stored_games_ids:
            current_player_count = SteamClient.get_current_player_count(game_id)
            self._db.add_data(game_id, current_player_count, time_stamp)
            # 1s timeout to avoid "HTTP 429 (Too Many Requests)"
            if self.stop_event.wait(timeout=1):
                break
        logger.info("Updated %s games.", len(stored_games_ids))

    def _time_handler(self) -> None:
        """Handle the sleep time.

        If a request goes longer than the update intervall:
        update_time > update_intervall -> the handler automatically skips and waits
        for the next timeslot
        """
        self._time_sync()
        start_time = time.monotonic()

        while not self.stop_event.is_set():
            start_time = time.monotonic()
            self._update_game_counts()
            if self.stop_event.wait(timeout=self.seafti_delay):
                break

            finish_time = time.monotonic()
            prosses_time: float = finish_time - start_time
            if prosses_time > self.update_intervall:
                logger.warning(
                    "API readout took too long: %s s. "
                    "Maybe too many games or bad connection. Skip next measure.",
                    int(prosses_time) - self.seafti_delay,
                )
            sleep_time = self.update_intervall - (prosses_time % self.update_intervall)
            if self.stop_event.wait(timeout=sleep_time):
                break

    def start(self) -> None:
        """Start the DataGrabber in its own thread."""
        threading.Thread(
            target=self._time_handler,
            args=(),
            daemon=True,
        ).start()

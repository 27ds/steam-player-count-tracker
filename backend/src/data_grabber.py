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
        update_interval: Time between updates.
    """

    def __init__(
        self,
        stop_event: threading.Event,
        db: DBClient,
        update_interval: int,
        sync_target: int,
        safety_delay: int,
    ) -> None:
        self._db: DBClient = db
        self.stop_event: threading.Event = stop_event
        self.update_interval: int = update_interval
        self.sync_target: int = sync_target
        self.safety_delay: int = safety_delay  # Wait time after the API calls

    def _time_sync(self) -> None:
        """Wait for the correct time to start.

        e.g. sync_target = 60 means the timer starts at full minute.
        or sync_target = 60*5 with 5 min update_interval gets data at
        17:00, 17:05, 17:10, ...
        """
        now: float = time.time()
        sync_delay: float = self.sync_target - (now % self.sync_target)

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
        time_stamp: datetime = datetime.now(UTC)

        stored_games_ids: list[int] = self._get_stored_game_ids()
        for game_id in stored_games_ids:
            current_player_count: int = SteamClient.get_current_player_count(game_id)
            if current_player_count < 0:  # -1 steam client error
                continue
            self._db.add_data(game_id, current_player_count, time_stamp)
            # 1s timeout to avoid "HTTP 429 (Too Many Requests)"
            if self.stop_event.wait(timeout=1):
                break
        logger.info("Updated %s games.", len(stored_games_ids))

    def _time_handler(self) -> None:
        """Handle the sleep time.

        If a request goes longer than the update intervall:
        update_time > update_interval -> the handler automatically skips and waits
        for the next timeslot
        """
        self._time_sync()
        start_time: float = time.monotonic()

        while not self.stop_event.is_set():
            start_time: float = time.monotonic()
            self._update_game_counts()
            if self.stop_event.wait(timeout=self.safety_delay):
                break

            finish_time: float = time.monotonic()
            process_time: float = finish_time - start_time
            if process_time > self.update_interval:
                logger.warning(
                    "API readout took too long: %s s. "
                    "Maybe too many games or bad connection. Skip next measure.",
                    int(process_time) - self.safety_delay,
                )
            sleep_time: float = (self.update_interval -
                                 (process_time % self.update_interval))
            if self.stop_event.wait(timeout=sleep_time):
                break

    def start(self) -> None:
        """Start the DataGrabber in its own thread."""
        threading.Thread(
            target=self._time_handler,
            args=(),
            daemon=True,
        ).start()

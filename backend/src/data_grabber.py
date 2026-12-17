"""Logic for getting data."""

import logging
import threading
import time
from datetime import UTC, datetime

logger = logging.getLogger(__name__)


class DataGrabber:
    """Start a Thread witch get data form Steam-API in a invervall.

    Args:
        update_intervall: time betwenn updates
    """

    def __init__(self, stop_event: threading.Event, update_intervall: int) -> None:
        self.stop_event = stop_event
        self.update_intervall: int = update_intervall
        self.sync_target = 5
        self.seafti_delay = 5  # wait time after the api calls

    def _time_sync(self) -> None:
        """Wait for the corect time to start.

        e.g. sync_target = 60 means the timer starts at full minit.
        or sync_target = 60*5 with 5 min update_intervall get date at
        17:00, 17:05, 17:10, ...
        """
        now = time.time()
        sync_delay = self.sync_target - (now % self.sync_target)

        logger.info("wait %s for time sync", int(sync_delay))
        if not self.stop_event.wait(timeout=sync_delay):
            logger.info(
                "Data grabber startet at %s", datetime.now(UTC).strftime("%H:%M:%S")
            )

    def _do_som_work(self) -> None:
        print(f"got work at: {datetime.now().strftime('%H:%M:%S')}")

    def _time_handler(self) -> None:
        """Handle the sleep time.

        If a request goes longer than the update intervall:
        update_time > update_intervall -> the handler automaticli skip and wait for the
        next timeslot
        """
        self._time_sync()
        start_time = time.monotonic()

        while not self.stop_event.is_set():
            start_time = time.monotonic()
            self._do_som_work()
            if self.stop_event.wait(timeout=self.seafti_delay):
                break

            finish_time = time.monotonic()
            prosses_time: float = finish_time - start_time
            if prosses_time > self.update_intervall:
                logger.warning(
                    "API read out took too long: %s s. "
                    "Maybe too many games or bad connection. Skip next measure.",
                    int(prosses_time) - self.seafti_delay,
                )
            sleep_time = self.update_intervall - (prosses_time % self.update_intervall)
            if self.stop_event.wait(timeout=sleep_time):
                break

        print("aaa")

    def start(self) -> None:
        """Start the DataGrabber in a own Thread."""
        threading.Thread(
            target=self._time_handler,
            args=(),
            daemon=True,
        ).start()


if __name__ == "__main__":
    # local test
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    stop_event = threading.Event()
    data_grabber = DataGrabber(stop_event, 15)
    data_grabber.start()

    input("press enter to stop: ")
    stop_event.set()

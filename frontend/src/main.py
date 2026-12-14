#!/usr/bin/env python3
"""Application main file of the Steam Player Count Tracker frontend."""

import logging
import os
import signal
import sys
import tomllib
from pathlib import Path
from types import FrameType

from api_client import APIClient
from web import WebApp

logger = logging.getLogger(__name__)


def handle_sigterm(signum: int, _frame: FrameType | None) -> None:
    """Stop the web server when Docker sends SIGTERM / SIGINT.

    Python running as PID 1 in a container ignores SIGTERM without a handler,
    so `docker compose down` would wait 10s and then kill the container.
    Raising SystemExit ends Flask's blocking app.run() cleanly.
    """
    logger.info("Received %s, shutting down", signal.Signals(signum).name)
    sys.exit(0)


def main() -> None:
    """Initialize and start the frontend."""
    signal.signal(signal.SIGTERM, handle_sigterm)
    signal.signal(signal.SIGINT, handle_sigterm)

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    logger.info("Start Steam Player Count Tracker frontend")

    config_path = Path(__file__).resolve().parent.parent / "config.toml"
    with open(config_path, "rb") as config_file:
        config = tomllib.load(config_file)
    logger.info("Read Config")

    # BACKEND_URL from the environment wins over config.toml
    backend_url = os.environ.get("BACKEND_URL", config["backend"]["url"])
    client = APIClient(backend_url, timeout=config["backend"]["timeout"])
    logger.info("Using backend at %s", backend_url)

    web = WebApp(client)

    # bound inside container to the configured port
    web.app.run(
        host="0.0.0.0",  # noqa: S104
        port=config["server"]["port"],
        debug=config["server"]["debug"],
    )


if __name__ == "__main__":
    main()

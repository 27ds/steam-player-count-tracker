#!/usr/bin/env python3
"""Application main file of the Steam Player Count Tracker frontend."""

import logging
import os
import tomllib
from pathlib import Path

from api_client import APIClient
from web import WebApp

logger = logging.getLogger(__name__)


def main() -> None:
    """Initialize and start the frontend."""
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

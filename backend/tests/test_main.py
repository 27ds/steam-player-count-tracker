"""Unit tests for the main program."""

import unittest
from unittest.mock import MagicMock

from src.main import HandleAPI


class TestHealthCheck(unittest.TestCase):
    """Unittests to check the health_check in main HandleAPI."""

    def test_healthy_when_db_ok(self) -> None:
        """Database reachable: True."""
        db = MagicMock()
        db.healthcheck.return_value = True

        self.assertTrue(HandleAPI(db).health_check())

    def test_healthy_when_db_down(self) -> None:
        """Database not reachable: False and Warning."""
        db = MagicMock()
        db.healthcheck.return_value = False

        with self.assertLogs("src.main", level="WARNING"):
            self.assertFalse(HandleAPI(db).health_check())


if __name__ == "__main__":
    unittest.main()

"""Sample Python file for testing the parser."""

import os
from pathlib import Path
from typing import Optional


class UserService:
    """Handles user operations."""

    def __init__(self, db_connection: str) -> None:
        self.db = db_connection
        self._cache: dict[str, str] = {}

    def get_user(self, user_id: str) -> Optional[dict]:
        """Fetch a user by ID."""
        if user_id in self._cache:
            return {"id": user_id, "cached": True}
        return None

    @staticmethod
    def validate_email(email: str) -> bool:
        """Check if an email is valid."""
        return "@" in email and "." in email


def process_data(items: list[str], threshold: int = 10) -> list[str]:
    """Process a list of items, filtering by threshold."""
    return [item for item in items if len(item) > threshold]


def helper() -> None:
    """A simple helper function."""
    pass

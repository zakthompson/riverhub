import json
import logging
import os
from pathlib import Path
from typing import Any, Dict

logger = logging.getLogger(__name__)


class SettingsNotSavedError(Exception):
    """A setting applies for now, but will be forgotten when the hub restarts."""


class SettingsService:
    """Remembers choices made on the phone page in a JSON file."""

    def __init__(self, settings_file: str):
        self._settings_file = Path(settings_file)
        self._settings = self._load()

    def get(self, key: str) -> Any:
        """A saved setting, or None. The file can be edited by hand, so check it."""
        return self._settings.get(key)

    def save(self, key: str, value: Any) -> None:
        self._settings[key] = value
        # Swap in a finished file so losing power mid-write can't corrupt it
        temp_file = self._settings_file.with_suffix(".tmp")
        try:
            temp_file.write_text(json.dumps(self._settings, indent=2))
            os.replace(temp_file, self._settings_file)
        except OSError as error:
            logger.error(f"Error saving settings: {error}")
            raise SettingsNotSavedError(str(error)) from error

    def _load(self) -> Dict[str, Any]:
        if not self._settings_file.exists():
            return {}
        try:
            settings = json.loads(self._settings_file.read_text())
            if not isinstance(settings, dict):
                raise ValueError("not a JSON object")
            return settings
        except (OSError, ValueError) as error:
            logger.error(f"Using default settings, can't read the file: {error!r}")
            return {}

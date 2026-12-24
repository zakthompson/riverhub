import logging
from typing import Any, Dict, List

from .settings_service import SettingsService

logger = logging.getLogger(__name__)

ROUTINE_IDS = ("morning", "night")
ROUTINES_SETTING = "routines"


def is_item_list(value: Any) -> bool:
    return (
        isinstance(value, list)
        and all(isinstance(item, str) for item in value)
        and len(set(value)) == len(value)
    )


class RoutineService:
    """
    Remembers which items each routine has, in order. The frontend owns the items
    themselves, so here they are only IDs.
    """

    def __init__(self, settings: SettingsService):
        self._settings = settings
        saved = settings.get(ROUTINES_SETTING)
        choices = saved if isinstance(saved, dict) else {}
        self._items: Dict[str, List[str]] = {
            routine_id: choices[routine_id]
            if is_item_list(choices.get(routine_id))
            else []
            for routine_id in ROUTINE_IDS
        }

    def set_items(self, routine_id: str, items: List[str]) -> None:
        """Replace a routine's items, which takes effect even if saving them fails"""
        if routine_id not in self._items:
            raise KeyError(routine_id)
        if not is_item_list(items):
            raise ValueError("A routine can't have the same item twice")
        self._items[routine_id] = items
        logger.info(f"Routine {routine_id} changed to {items}")
        self._settings.save(ROUTINES_SETTING, self._items)

    def describe(self) -> Dict[str, List[str]]:
        """Every routine's items, as sent to the pages"""
        return dict(self._items)

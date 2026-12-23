import asyncio
import json
import logging
import os
from pathlib import Path
from typing import Dict, Optional, Union
from dataclasses import dataclass, asdict

logger = logging.getLogger(__name__)

WATCH_INTERVAL_SECONDS = 1.0


@dataclass
class CardMapping:
    """Card mapping configuration"""
    type: str  # 'sonos', 'lights', etc.
    data: Union[str, dict]
    name: Optional[str] = None


class CardMappingService:
    """
    Manages card mappings stored in JSON file.
    Each RFID card ID maps to an action configuration.
    Automatically reloads when the file changes.
    """

    def __init__(self, mappings_file: str = "card-mappings.json"):
        self.mappings_file = Path(mappings_file)
        self.mappings: Dict[str, CardMapping] = {}
        self.loaded = False
        self._watch_task: Optional[asyncio.Task] = None
        self._last_mtime: Optional[float] = None

    async def load(self) -> None:
        """Load card mappings from file"""
        if not self.mappings_file.exists():
            logger.warning(f"Card mappings file not found: {self.mappings_file}")
            logger.info("Creating empty mappings file...")
            await self._save()
            self.loaded = True
            return

        # Recorded even if parsing fails, so a bad file is reported once, not every poll
        self._last_mtime = self.mappings_file.stat().st_mtime
        # Known cards keep working, but saving over an unreadable file is blocked
        self.loaded = False

        try:
            data = json.loads(self.mappings_file.read_text())

            # Convert dict to CardMapping objects
            self.mappings = {
                card_id: CardMapping(**mapping_data)
                for card_id, mapping_data in data.get("cards", {}).items()
            }

            logger.info(f"Loaded {len(self.mappings)} card mapping(s)")
            self.loaded = True
        except Exception as error:
            logger.error(f"Error loading card mappings: {error}")
            raise

    def get_mapping(self, card_id: str) -> Optional[CardMapping]:
        """Get mapping for a specific card ID"""
        return self.mappings.get(card_id)

    async def set_mapping(
        self,
        card_id: str,
        type_: str,
        data: Union[str, dict],
        name: Optional[str] = None,
    ) -> None:
        """Set mapping for a card ID"""
        await self.merge_mappings({card_id: CardMapping(type_, data, name)})
        logger.info(f"Saved mapping for card {card_id} ({type_})")

    async def merge_mappings(self, mappings: Dict[str, CardMapping]) -> None:
        """Add or replace several cards at once, keeping all others"""
        if not self.loaded:
            await self.load()

        self.mappings.update(mappings)
        await self._save()

    async def delete_mapping(self, card_id: str) -> bool:
        """Delete mapping for a card ID"""
        if not self.loaded:
            await self.load()

        if card_id not in self.mappings:
            return False

        del self.mappings[card_id]
        await self._save()
        logger.info(f"Deleted mapping for card {card_id}")
        return True

    def get_all_mappings(self) -> Dict[str, CardMapping]:
        """Get all mappings"""
        if not self.loaded:
            raise RuntimeError("Card mappings not loaded. Call load() first.")

        return self.mappings

    async def _save(self) -> None:
        """Save mappings to file"""
        try:
            # Convert CardMapping objects to dicts
            data = {
                "cards": {
                    card_id: asdict(mapping)
                    for card_id, mapping in self.mappings.items()
                }
            }

            # Swap in a finished file so losing power mid-write can't corrupt it
            temp_file = self.mappings_file.with_suffix(".tmp")
            temp_file.write_text(json.dumps(data, indent=2))
            os.replace(temp_file, self.mappings_file)
            self._last_mtime = self.mappings_file.stat().st_mtime
        except Exception as error:
            logger.error(f"Error saving card mappings: {error}")
            raise

    async def start_watching(self) -> None:
        """Start watching the mappings file for changes"""
        if self._watch_task is not None:
            logger.warning("File watching already started")
            return

        self._watch_task = asyncio.create_task(self._watch_file())
        logger.info(f"Started watching {self.mappings_file} for changes")

    async def stop_watching(self) -> None:
        """Stop watching the mappings file"""
        if self._watch_task:
            self._watch_task.cancel()
            try:
                await self._watch_task
            except asyncio.CancelledError:
                pass
            self._watch_task = None
            logger.info("Stopped watching card mappings file")

    async def _watch_file(self) -> None:
        """Watch the mappings file and reload on changes (polling approach)"""
        while True:
            await asyncio.sleep(WATCH_INTERVAL_SECONDS)
            try:
                await self.reload_if_changed()
            except Exception as error:
                logger.error(f"Error reloading card mappings: {error}")

    async def reload_if_changed(self) -> None:
        """Reload if the file differs from the version we last read or wrote"""
        if not self.mappings_file.exists():
            return
        if self.mappings_file.stat().st_mtime != self._last_mtime:
            logger.info("Card mappings file changed, reloading...")
            await self.load()

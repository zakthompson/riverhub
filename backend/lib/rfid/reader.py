import logging
import threading
import time
from abc import ABC, abstractmethod
from typing import Optional

logger = logging.getLogger(__name__)

WRITE_TIMEOUT_SECONDS = 10.0
WRITE_RETRY_SECONDS = 0.1


class RFIDReaderInterface(ABC):
    """Abstract interface for RFID reading/writing"""

    @abstractmethod
    def read_card(self) -> Optional[tuple[str, str]]:
        """Read RFID card and return (card_id, data) tuple or None"""
        pass

    @abstractmethod
    def write_card(self, data: str) -> bool:
        """Write data to RFID card. Returns True if successful"""
        pass


class RealRFIDReader(RFIDReaderInterface):
    """Real RFID reader using RC522 hardware"""

    def __init__(self):
        try:
            from mfrc522 import SimpleMFRC522

            self.reader = SimpleMFRC522()
            logger.info("Real RFID reader initialized (RC522)")
        except ImportError as e:
            logger.error("Failed to import mfrc522 library. Install with: pip install mfrc522")
            raise
        except Exception as e:
            logger.error(f"Failed to initialize RFID reader: {e}")
            raise

    def read_card(self) -> Optional[tuple[str, str]]:
        """Read RFID card using read_no_block for non-blocking operation"""
        try:
            card_id, text = self.reader.read_no_block()
            # The ID alone identifies a card; its text is often unreadable or blank
            return (str(card_id), (text or "").strip()) if card_id else None
        except Exception as e:
            logger.error(f"Error reading RFID card: {e}")
            return None

    def write_card(self, data: str) -> bool:
        """Write data to whichever card is presented before the timeout"""
        deadline = time.monotonic() + WRITE_TIMEOUT_SECONDS
        try:
            while time.monotonic() < deadline:
                card_id, _ = self.reader.write_no_block(data)
                if card_id:
                    return True
                time.sleep(WRITE_RETRY_SECONDS)
            logger.warning("No card presented for writing")
            return False
        except Exception as e:
            logger.error(f"Error writing to RFID card: {e}")
            return False


class MockRFIDReader(RFIDReaderInterface):
    """Mock RFID reader for testing without hardware"""

    def __init__(self):
        self.mock_cards: dict[str, str] = {
            "mock123": "spotify:playlist:37i9dQZF1DXcBWIGoYBM5M",
            "mock456": "spotify:playlist:37i9dQZF1DX0XUsuxWHRQd",
            "mock789": "spotify:playlist:37i9dQZF1DXaPCIWxzZwR1",
        }
        self.current_card_index = 0
        self.card_ids = list(self.mock_cards.keys())
        self.simulated_card_present = False
        self.last_mock_read_time = 0
        logger.info("Mock RFID reader initialized")
        logger.info(f"Available mock cards: {', '.join(self.card_ids)}")

    def read_card(self) -> Optional[tuple[str, str]]:
        """
        Simulate card reading. Returns a card every 5 seconds in rotation.
        This simulates a user tapping different cards.
        """
        current_time = time.time()

        # Simulate a card tap every 5 seconds
        if current_time - self.last_mock_read_time >= 5.0:
            self.last_mock_read_time = current_time
            card_id = self.card_ids[self.current_card_index]
            data = self.mock_cards[card_id]
            self.current_card_index = (self.current_card_index + 1) % len(self.card_ids)
            logger.info(f"Mock card read: {card_id} -> {data}")
            return (card_id, data)

        return None

    def write_card(self, data: str) -> bool:
        """Simulate writing to a card"""
        logger.info(f"Mock: Would write data: {data}")
        # In mock mode, just log and return success
        return True


class RFIDReader:
    """
    Reports each card once when it is tapped, however long it then stays put.
    """

    def __init__(self, mode: str = "real", removal_seconds: float = 2.0):
        self.removal_seconds = removal_seconds
        self.present_card_id: Optional[str] = None
        self.missing_since: Optional[float] = None
        # Polling and writing share one SPI bus
        self.lock = threading.Lock()
        self.implementation: RFIDReaderInterface = (
            MockRFIDReader() if mode == "mock" else RealRFIDReader()
        )

    def read_card(self) -> Optional[tuple[str, str]]:
        """Return (card_id, data) if a card was just tapped, None otherwise."""
        with self.lock:
            result = self.implementation.read_card()

        if not self._is_new_tap(result[0] if result else None):
            return None
        return result

    def write_card(self, data: str) -> bool:
        """Write data to RFID card"""
        with self.lock:
            return self.implementation.write_card(data)

    def _is_new_tap(self, card_id: Optional[str]) -> bool:
        """
        A resting card is missed by some polls, so it only counts as lifted once
        unseen for removal_seconds. That is timed from the first missed poll, not
        the last sighting, because polling pauses while a tap is being handled.
        """
        now = time.monotonic()

        if card_id is None:
            if self.missing_since is None:
                self.missing_since = now
            return False

        was_lifted = (
            self.missing_since is not None
            and now - self.missing_since >= self.removal_seconds
        )
        is_new = card_id != self.present_card_id or was_lifted
        self.present_card_id = card_id
        self.missing_since = None
        return is_new

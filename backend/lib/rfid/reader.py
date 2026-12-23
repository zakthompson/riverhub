import logging
import threading
import time
from abc import ABC, abstractmethod
from collections import deque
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
    """Stands in for the hardware: reads a card only when told one was tapped"""

    def __init__(self):
        # Taps arrive from another thread; deque appends and pops are atomic
        self._waiting_tap: deque[str] = deque(maxlen=1)
        logger.info("Mock RFID reader initialized")

    def tap(self, card_id: str) -> None:
        """Briefly present a card, replacing any that hasn't been read yet"""
        self._waiting_tap.append(card_id)

    def read_card(self) -> Optional[tuple[str, str]]:
        return (self._waiting_tap.pop(), "") if self._waiting_tap else None

    def write_card(self, data: str) -> bool:
        logger.info(f"Mock: Would write data: {data}")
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

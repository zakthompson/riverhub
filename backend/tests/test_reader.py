import pytest

import reader
from reader import RFIDReader
from services.rfid_service import RFIDService

CARD = ("111", "text")
OTHER_CARD = ("222", "text")


@pytest.fixture
def clock(monkeypatch):
    now = {"time": 100.0}
    monkeypatch.setattr(reader.time, "monotonic", lambda: now["time"])
    return now


@pytest.fixture
def poll(clock):
    """Poll once with the given card in view (or None), then wait."""
    rfid = RFIDReader(mode="mock", removal_seconds=2.0)

    def _poll(result, then_wait=0.5):
        rfid.implementation.read_card = lambda: result
        tapped = rfid.read_card()
        clock["time"] += then_wait
        return tapped

    return _poll


def test_resting_card_is_reported_once(poll):
    assert poll(CARD) == CARD
    assert [poll(CARD) for _ in range(100)] == [None] * 100


def test_resting_card_survives_missed_polls(poll):
    poll(CARD)
    assert [poll(r) for r in [None, CARD, None, None, None, CARD]] == [None] * 6


def test_lifted_card_can_be_tapped_again(poll):
    poll(CARD)
    for _ in range(10):
        poll(None)
    assert poll(CARD) == CARD


def test_different_card_is_reported_immediately(poll):
    poll(CARD)
    assert poll(OTHER_CARD) == OTHER_CARD
    assert poll(CARD) == CARD


def test_pause_in_polling_is_not_a_lifted_card(poll):
    """Handling a tap can block polling for longer than removal_seconds."""
    poll(CARD, then_wait=30)
    assert poll(None) is None
    assert poll(CARD) is None


def test_second_try_after_a_short_pause_counts(poll):
    """A child whose first tap did nothing will soon tap again."""
    poll(CARD)
    for _ in range(4):
        poll(None)
    assert poll(CARD) == CARD


@pytest.fixture
def mock_rfid(clock):
    return RFIDReader(mode="mock", removal_seconds=2.0)


def test_mock_reader_is_silent_until_tapped(mock_rfid):
    assert [mock_rfid.read_card() for _ in range(20)] == [None] * 20
    mock_rfid.implementation.tap("111")
    assert mock_rfid.read_card() == ("111", "")
    assert mock_rfid.read_card() is None


def test_mock_reader_keeps_only_the_latest_waiting_tap(mock_rfid):
    mock_rfid.implementation.tap("111")
    mock_rfid.implementation.tap("222")
    assert mock_rfid.read_card() == ("222", "")
    assert mock_rfid.read_card() is None


def test_quick_repeat_tap_is_ignored_like_on_the_hub(mock_rfid, clock):
    mock_rfid.implementation.tap("111")
    assert mock_rfid.read_card() == ("111", "")
    assert mock_rfid.read_card() is None
    mock_rfid.implementation.tap("111")
    assert mock_rfid.read_card() is None
    assert mock_rfid.read_card() is None
    clock["time"] += 2.0
    mock_rfid.implementation.tap("111")
    assert mock_rfid.read_card() == ("111", "")


def test_service_passes_taps_to_the_mock_reader(clock):
    service = RFIDService(mode="mock")
    service.tap("111")
    assert service.reader.read_card() == ("111", "")


def test_service_refuses_to_fake_taps_on_real_hardware():
    service = RFIDService(mode="mock")
    service.mode = "real"
    with pytest.raises(RuntimeError):
        service.tap("111")

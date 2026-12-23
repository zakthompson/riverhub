import io
from urllib.error import HTTPError, URLError

import pytest

from dev import hub
from dev.hub import HubUnavailableError, fetch_hub_cards
from services.card_mapping_service import CardMapping

HUB_URL = "http://hub.test:8765"


@pytest.fixture
def reply(monkeypatch):
    """Make the hub answer with the given bytes, or raise the given error."""
    requested = []

    def _reply(result):
        def urlopen(url, timeout):
            requested.append(url)
            if isinstance(result, Exception):
                raise result
            return io.BytesIO(result)

        monkeypatch.setattr(hub.urllib.request, "urlopen", urlopen)
        return requested

    return _reply


def test_reads_cards(reply):
    requested = reply(
        b'{"cards": {"1": {"type": "sonos", "data": "url:a", "name": "A"}}}'
    )
    assert fetch_hub_cards(HUB_URL) == {"1": CardMapping("sonos", "url:a", "A")}
    assert requested == [f"{HUB_URL}/api/cards"]


@pytest.mark.parametrize(
    "result",
    [
        URLError("No route to host"),
        HTTPError(HUB_URL, 500, "Internal Server Error", None, None),
        TimeoutError("timed out"),
        b"<html>",
        b"[]",
        b'{"cards": []}',
        b'{"cards": {"1": {"bogus": 1}}}',
        b'{"cards": {"1": "url:a"}}',
    ],
    ids=str,
)
def test_unusable_replies_are_reported(reply, result):
    reply(result)
    with pytest.raises(HubUnavailableError, match=HUB_URL):
        fetch_hub_cards(HUB_URL)


def test_bad_address_is_reported():
    with pytest.raises(HubUnavailableError, match="riverhub.local"):
        fetch_hub_cards("riverhub.local")

import asyncio
import json
import os

import pytest

from services.card_mapping_service import CardMappingService

GOOD = json.dumps({"cards": {"111": {"type": "sonos", "data": "url:a"}}})


@pytest.fixture
def path(tmp_path):
    return tmp_path / "cards.json"


def edit(path, content, mtime):
    path.write_text(content)
    os.utime(path, (mtime, mtime))


def test_edits_to_an_auto_created_file_are_noticed(path):
    service = CardMappingService(str(path))
    asyncio.run(service.load())
    edit(path, GOOD, mtime=1000)  # older, as rsync can leave it
    asyncio.run(service.reload_if_changed())
    assert service.get_mapping("111").data == "url:a"


def test_bad_edit_keeps_known_cards_and_is_never_overwritten(path):
    edit(path, GOOD, mtime=1000)
    service = CardMappingService(str(path))
    asyncio.run(service.load())

    edit(path, "{oops", mtime=2000)
    with pytest.raises(json.JSONDecodeError):
        asyncio.run(service.reload_if_changed())
    assert service.get_mapping("111")
    with pytest.raises(json.JSONDecodeError):
        asyncio.run(service.set_mapping("222", "sonos", "url:b"))
    assert path.read_text() == "{oops"

    edit(path, GOOD, mtime=3000)
    asyncio.run(service.reload_if_changed())
    asyncio.run(service.set_mapping("222", "sonos", "url:b"))
    assert set(json.loads(path.read_text())["cards"]) == {"111", "222"}

# Dev Environment Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `./dev.sh` on a Mac opens a page that stands in for the hub: app preview, speaker picker, editable card list and a tap button for each card.

**Architecture:** `main.py` gains a `create_app` factory. A dev-only entry point, `dev_server.py`, calls it with a tap-driven mock reader and a speaker that can be switched at runtime, then adds `/dev/*` routes. A second Vite page, `dev.html`, embeds the unmodified app in an iframe and talks to those routes.

**Tech Stack:** Python/FastAPI, SoCo, React, TypeScript, Vite, Tailwind, TanStack Query (new, dev dependency), httpx (new, tests only).

**Spec:** `docs/superpowers/specs/2026-12-23-dev-environment-design.md`

## Global Constraints

- **Never play audio on a real speaker while building or testing.** Automated tests use fakes and browser checks use "None". Only read-only discovery may touch real speakers. Task 7 has the one real-speaker check, and it needs Zak's go-ahead at that moment.
- Never write to, deploy to or restart anything on the Pi. The only hub request is `GET /api/cards`.
- `uvicorn main:app` must behave as it does today and expose no `/dev` route. `vite build` must not include the dev page.
- `main.py`, `services/` and `lib/` stay Python 3.9 compatible (`Optional[X]`, not `X | None`).
- Preview size is 1280x720. Each `./dev.sh` run starts on None; a backend reload keeps the chosen speaker and the pretend speaker's playback, and never sends a real speaker a command.
- Default hub address: `http://riverhub.local:8765`. Default protected speaker: `Nursery Speaker`.
- Follow `CLAUDE.md`: simplest working solution, small functions, comments only for the non-obvious.
- Backend commands run in `backend/`, frontend commands in `frontend/`. Commit messages carry no attribution lines.

## Review Focus

1. **The same card is tapped after switching speakers.** It must play on the new speaker, not be ignored as "already playing". (Task 6)
2. **The chosen speaker is grouped with the Nursery Speaker.** Commands must be refused, or the music would play in the nursery too. (Task 4)
3. **The speaker is switched while a tap is still starting music.** Later taps must keep working. `SonosService.stop_polling` cancels queued work, and a `CancelledError` would end the RFID poll loop for good. (Task 4)
4. **The hub answers with an error or something that isn't a card list.** The local list must be untouched and the page must say why. (Task 5)
5. **A card has no name, or its data is an object** (as planned for lights). The pretend speaker and the page must still work. (Tasks 3 and 7)

## Files

| File | Responsibility |
|---|---|
| `backend/main.py` (modify) | `create_app` factory, `Services`, `get_services` |
| `backend/lib/rfid/reader.py`, `backend/services/rfid_service.py` (modify) | Mock reader driven by taps |
| `backend/services/card_mapping_service.py` (modify) | Merge several cards in one save |
| `backend/dev/simulated_speaker.py` | The pretend speaker behind "None" |
| `backend/dev/switchable_speaker.py` | Speaker switching, nursery protection, discovery |
| `backend/dev/hub.py` | Fetch cards from the hub |
| `backend/dev/session.py` | What survives a backend reload |
| `backend/dev/routes.py`, `backend/dev_server.py` | `/dev/*` API and dev entry point |
| `frontend/dev.html`, `frontend/src/dev/*` | The dev page |

---

### Task 1: App factory

**Files:** Modify `backend/main.py`, `backend/requirements-dev.txt`. Test: `backend/tests/test_main.py`.

**Interfaces — produces (in `main.py`):**

```python
@dataclass
class Services:
    rfid: RFIDService
    sonos: SonosService
    card_mappings: CardMappingService
    ws_manager: WebSocketManager
    integration: IntegrationService

def get_services(connection: HTTPConnection) -> Services   # reads app.state.services

SONOS_OPTIONS: Dict[str, Any]   # the five keyword options passed to SonosService today

def create_app(
    create_rfid: Callable[[], RFIDService] = create_rfid_service,
    create_sonos: Callable[[CardMappingService], SonosService] = create_sonos_service,
    card_mappings_file: str = CARD_MAPPINGS_FILE,
) -> FastAPI

app = create_app()
```

- [ ] **Step 1:** Add `httpx==0.28.1` to `requirements-dev.txt` and install it: `venv/bin/python -m pip install -r requirements-dev.txt`.
- [ ] **Step 2: Write the failing tests.** The fixture builds `create_app` with `RFIDService(mode="mock", poll_interval=60)`, a fake speaker (`speaker_name = "Fake"`, `is_reachable()` returns `True`, async no-op `start_polling`, no-op `stop_polling`) and a card file in `tmp_path`, inside `with TestClient(app) as client`.

```python
def test_health_reports_the_injected_speaker(client):
    assert client.get("/health").json()["sonos"] == {"connected": True, "speaker": "Fake"}

def test_cards_can_be_added_listed_and_deleted(client):
    card = {"type": "sonos", "data": "url:a", "name": "A"}
    assert client.post("/api/cards/1", json=card).status_code == 200
    assert client.get("/api/cards").json() == {"cards": {"1": card}}
    assert client.delete("/api/cards/1").status_code == 200
    assert client.delete("/api/cards/1").status_code == 404

def test_real_app_has_no_dev_routes():
    assert not [r.path for r in main.app.routes if r.path.startswith("/dev")]
```

- [ ] **Step 3:** Run `venv/bin/python -m pytest tests/test_main.py -v`. Expected: FAIL, no `create_app`.
- [ ] **Step 4: Implement.** Move the endpoints onto a module-level `APIRouter`, each taking `services: Services = Depends(get_services)` (`HTTPConnection` from `fastapi.requests` serves both HTTP and WebSocket routes). Build the services in the lifespan, in today's order, and store them on `app.state.services`. Delete the module globals. `/health` reports `services.sonos.speaker_name`. Include the router before the production catch-all route.
- [ ] **Step 5:** Run `venv/bin/python -m pytest`. Expected: all pass.
- [ ] **Step 6:** Commit: `Build the backend app from a factory`.

### Task 2: Tap-driven mock reader

**Files:** Modify `backend/lib/rfid/reader.py`, `backend/services/rfid_service.py`, `backend/lib/rfid/README.md`. Test: `backend/tests/test_reader.py`.

**Interfaces — produces:** `MockRFIDReader.tap(card_id: str) -> None`; `RFIDService.tap(card_id: str) -> None`, which raises `RuntimeError` unless the mode is `"mock"`.

- [ ] **Step 1: Write the failing tests.**

```python
def test_mock_reader_is_silent_until_tapped(clock):
    rfid = RFIDReader(mode="mock", removal_seconds=2.0)
    assert [rfid.read_card() for _ in range(20)] == [None] * 20
    rfid.implementation.tap("111")
    assert rfid.read_card() == ("111", "")
    assert rfid.read_card() is None

def test_mock_reader_keeps_only_the_latest_waiting_tap(clock):
    rfid = RFIDReader(mode="mock", removal_seconds=2.0)
    rfid.implementation.tap("111")
    rfid.implementation.tap("222")
    assert rfid.read_card() == ("222", "")
    assert rfid.read_card() is None

def test_quick_repeat_tap_is_ignored_like_on_the_hub(clock):
    rfid = RFIDReader(mode="mock", removal_seconds=2.0)
    rfid.implementation.tap("111")
    assert rfid.read_card() == ("111", "")
    assert rfid.read_card() is None
    rfid.implementation.tap("111")
    assert rfid.read_card() is None
    assert rfid.read_card() is None
    clock["time"] += 2.0
    rfid.implementation.tap("111")
    assert rfid.read_card() == ("111", "")
```

- [ ] **Step 2:** Run `venv/bin/python -m pytest tests/test_reader.py -v`. Expected: the new tests FAIL.
- [ ] **Step 3: Implement.** Replace the rotating mock cards with a `deque(maxlen=1)` of waiting taps; its append and pop are atomic, and taps arrive from another thread. Update the README's "Mock Reader" section.
- [ ] **Step 4:** Run `venv/bin/python -m pytest`. Expected: all pass.
- [ ] **Step 5:** Commit: `Drive the mock card reader with explicit taps`.

### Task 3: Pretend speaker

**Files:** Create `backend/dev/__init__.py` (empty), `backend/dev/simulated_speaker.py`. Test: `backend/tests/test_simulated_speaker.py`.

**Interfaces — consumes:** `SonosState`, `TrackInfo`, `extract_title_from_url` from `services.sonos_service`; `URL_PREFIX`, `TITLE_PREFIX` from `services.integration_service`.

**Produces:**

```python
@dataclass(frozen=True)
class SimulatedPlayback:
    name: Optional[str] = None      # None when nothing is loaded
    track_number: int = 1
    playback_state: str = STATE_STOPPED
    volume: int = 20
```

`SimulatedSpeaker(card_mappings: CardMappingService, poll_interval: float = 1.5, playback: SimulatedPlayback = SimulatedPlayback(), on_change: Callable[[SimulatedPlayback], None] = lambda _: None)` with the public methods of `SonosService` that `IntegrationService` and `main.py` use, plus `state() -> SonosState`. `speaker_name` is `"Simulated speaker"`.

Values: 5 tracks, titled `"{name} – Track {n}"`, artist `"Simulated artist"`, album `{name}`; starting volume 20; favorites are an empty list.

- [ ] **Step 1: Write the failing tests.** Drive the async methods with `asyncio.run`. `cards` holds `CardMapping("sonos", "url:https://x/album/1", "Moana")`, `CardMapping("sonos", "url:https://x/My%20Song.mp3")` and `CardMapping("lights", {"scene": "bed"}, "Bed")`.

```python
def test_starts_idle_and_reachable        # is_reachable, STOPPED, current_track is None, volume == 20
def test_playing_a_card_shows_its_name    # play_url("https://x/album/1") -> PLAYING, title "Moana – Track 1", album "Moana"
def test_unnamed_card_falls_back_to_the_link    # play_url("https://x/My%20Song.mp3") -> title "My Song – Track 1"
def test_favorite_uses_its_title          # play_favorite_by_title("Mr. Bean") -> title "Mr. Bean – Track 1"
def test_pause_and_resume                 # PAUSED_PLAYBACK keeps the track, then PLAYING
def test_next_and_previous_stop_at_the_ends     # previous on track 1 stays on 1; next x10 ends on 5
def test_stop_clears_the_track            # STOPPED, current_track is None
def test_play_with_nothing_loaded_does_nothing  # still STOPPED
def test_volume                           # set_volume(35) -> 35
def test_resumes_saved_playback           # playback=SimulatedPlayback("Moana", 3, "PLAYING", 35) -> title "Moana – Track 3", volume 35
def test_reports_each_change              # play_url then set_volume(35) -> on_change got both, the last with volume 35
def test_polling_reports_state            # start_polling(cb) with poll_interval=0.01 -> cb gets a reachable SonosState
```

- [ ] **Step 2:** Run `venv/bin/python -m pytest tests/test_simulated_speaker.py -v`. Expected: FAIL, no module.
- [ ] **Step 3: Implement.** Report state from a polling task at `poll_interval`, not right after each command, so the preview has the hub's real lag. To find a card's name, compare the source with each string `mapping.data` in `card_mappings.mappings` after removing its prefix.
- [ ] **Step 4:** Run the same command. Expected: PASS.
- [ ] **Step 5:** Commit: `Add a simulated speaker for development`.

### Task 4: Speaker switching and nursery protection

**Files:** Create `backend/dev/switchable_speaker.py`. Test: `backend/tests/test_switchable_speaker.py`.

**Interfaces — consumes:** `SimulatedSpeaker` (Task 3), `SonosService`.

**Produces:**

```python
class ConfirmationRequiredError(Exception)
class ProtectedSpeakerError(Exception)

def discover_speaker_names() -> List[str]   # sorted, unique player_name values from soco.discover; [] if none

class GuardedSonosService(SonosService):
    def __init__(self, speaker_name: str, protected: FrozenSet[str], **options)

class SwitchableSpeaker:
    selected: Optional[str]       # None means the simulated speaker
    speaker_name: str             # of the current speaker
    def __init__(self, create_simulated: Callable[[], SimulatedSpeaker],
                 create_real: Callable[[str], SonosService], protected: FrozenSet[str],
                 selected: Optional[str] = None)   # already confirmed earlier in this run
    def needs_confirmation(self, name: str) -> bool
    async def select(self, name: Optional[str], confirmed: bool = False) -> None
    async def list_speakers(self) -> List[str]
    # plus is_reachable, start_polling, stop_polling and every SonosService command, passed on to the current speaker
```

- [ ] **Step 1: Write the failing tests.** For the guard, set `_speaker` and `_reachable = True` directly on a `GuardedSonosService`. The fake speaker has a recording `play`, `zone_group_state.clear_cache` and `group.members` (objects with `player_name`). For switching, use fakes that record calls.

```python
def test_refuses_commands_while_grouped_with_a_protected_speaker
    # "Office" grouped with "Nursery Speaker": play() raises ProtectedSpeakerError, nothing recorded,
    # and the message names both speakers
def test_allows_commands_when_not_grouped         # play recorded, group cache cleared first
def test_a_protected_speaker_chosen_on_purpose_works   # speaker_name "Nursery Speaker": play recorded
def test_starts_on_the_simulated_speaker          # selected is None
def test_can_start_on_a_restored_speaker          # selected="Office": create_real called, no commands sent
def test_protected_speaker_needs_confirmation     # select raises ConfirmationRequiredError, selection unchanged;
                                                  # with confirmed=True it is selected
def test_switching_moves_polling_and_commands     # old stop_polling called, new start_polling gets the same callback,
                                                  # play_url reaches only the new speaker
def test_switching_sends_no_command_to_the_old_speaker
def test_switching_reports_unreachable_first      # callback gets is_reachable=False with the new name before polling starts
def test_switch_waits_for_a_command_in_progress   # play_url blocked on an Event: select() doesn't finish or stop the old
                                                  # speaker until it is released, and play_url returns normally
def test_discovery_handles_no_speakers            # soco.discover patched to return None -> []
```

- [ ] **Step 2:** Run `venv/bin/python -m pytest tests/test_switchable_speaker.py -v`. Expected: FAIL, no module.
- [ ] **Step 3: Implement the guard.** Override `_command` so the check runs on the worker thread immediately before the command: clear `zone_group_state`'s cache, then refuse if any `group.members` name is in `protected - {speaker_name}`. The comment should say why: a group can change at any time, and grouped speakers play together.
- [ ] **Step 4: Implement switching.** One `asyncio.Lock` covers commands and `select`. Discovery stays outside the lock, since it takes 5 seconds when no speaker is around and would hold up taps. With a real speaker selected, discovery runs on that service's own worker (`_run`), because SoCo's caches are shared and unlocked; otherwise use `asyncio.to_thread`.
- [ ] **Step 5:** Run `venv/bin/python -m pytest`. Expected: all pass.
- [ ] **Step 6:** Commit: `Switch speakers at runtime and protect the nursery`.

### Task 5: Pull cards from the hub

**Files:** Create `backend/dev/hub.py`. Modify `backend/services/card_mapping_service.py`. Test: `backend/tests/test_hub.py`, `backend/tests/test_card_mapping_service.py`.

**Interfaces — produces:** `fetch_hub_cards(hub_url: str) -> Dict[str, CardMapping]` (blocking, 5 second timeout), `HubUnavailableError`, and `CardMappingService.merge_mappings(self, mappings: Dict[str, CardMapping]) -> None`.

- [ ] **Step 1: Write the failing tests.** Patch `urllib.request.urlopen` in `dev.hub`.

```python
def test_reads_cards                  # {"cards": {"1": {"type": "sonos", "data": "url:a", "name": "A"}}}
                                      # -> {"1": CardMapping("sonos", "url:a", "A")}; requested "<hub_url>/api/cards"
def test_unusable_replies_are_reported    # parametrize: URLError, HTTPError 500, TimeoutError, b"<html>", b"[]",
                                          # b'{"cards": []}', b'{"cards": {"1": {"bogus": 1}}}'
                                          # -> HubUnavailableError whose message contains the hub address
def test_merge_updates_and_keeps_local_cards
    # local {"1": old, "9": mine} merged with {"1": new, "2": other} -> {"1": new, "9": mine, "2": other}, also after a reload
```

- [ ] **Step 2:** Run `venv/bin/python -m pytest tests/test_hub.py tests/test_card_mapping_service.py -v`. Expected: the new tests FAIL.
- [ ] **Step 3: Implement.** `merge_mappings` saves once, and `set_mapping` now calls it.
- [ ] **Step 4:** Run `venv/bin/python -m pytest`. Expected: all pass.
- [ ] **Step 5:** Commit: `Pull card mappings from the hub`.

### Task 6: Dev server

**Files:** Create `backend/dev/session.py`, `backend/dev/routes.py`, `backend/dev_server.py`. Modify `dev.sh`, `backend/.env.example`. Test: `backend/tests/test_dev_server.py`.

**Interfaces — consumes:** everything above. **Produces:** `create_dev_app() -> FastAPI`, `app`, and this API:

| Request | Reply |
|---|---|
| `GET /dev/speakers` | `{"speakers": [{"name": "Office", "needsConfirmation": false}]}`; 502 if discovery raises |
| `GET /dev/speaker` | `{"name": null, "isReachable": true}` |
| `PUT /dev/speaker` with `{"name": "Office", "confirmed": false}` | same as `GET /dev/speaker`; 409 if confirmation is needed |
| `POST /dev/cards/{card_id}/tap` | `{"success": true}` |
| `POST /dev/cards/pull` | `{"pulled": 15, "total": 17}`; 502 with the reason if the hub is unusable |

`session.py` produces `Session(speaker: Optional[str] = None, playback: SimulatedPlayback = SimulatedPlayback())`, `load_session(path: Optional[Path]) -> Session` and `save_session(path: Optional[Path], session: Session) -> None`. The path comes from `DEV_SESSION_FILE`, which `dev.sh` sets to a new temporary file on each run, so it outlives reloads but not the run. With no path, a missing or empty file, or unreadable contents (logged), the session is the default.

New settings: `HUB_URL` and `PROTECTED_SPEAKERS` (comma-separated, spaces trimmed), with the defaults from Global Constraints.

- [ ] **Step 1: Write the failing tests.** The fixture patches `dev_server`'s module constants: a card file in `tmp_path` holding card `1` named `Moana`, poll intervals of 0.01 and `RFID_REMOVAL_SECONDS` of 0.05. It also replaces the real-speaker factory with one returning a `SimulatedSpeaker` whose `speaker_name` is the chosen name. A helper reads `/ws` messages until one matches, giving up after 500.

```python
def test_starts_on_none
def test_tap_plays_on_the_simulated_speaker      # card_read for "1", then sonos_state PLAYING "Moana – Track 1"
def test_tapping_an_unknown_card_is_reported     # card_read with error "Card not registered"
def test_same_card_plays_after_switching_speaker
    # tap 1 on None until PLAYING, PUT Office, tap 1 -> card_read without "ignored",
    # then sonos_state PLAYING with speakerName "Office"
def test_speaker_and_playback_survive_a_reload
    # same session file, new create_dev_app: tap 1 on None, reload -> sonos_state PLAYING "Moana – Track 1";
    # PUT Office, reload -> GET /dev/speaker name "Office"
def test_new_run_starts_on_none                  # a different, empty session file -> name null
def test_unreadable_session_starts_on_none       # file contains "{oops"
def test_nursery_needs_confirmation              # 409, speaker still None; 200 with confirmed true
def test_protected_speakers_are_flagged          # discovery patched to ["Nursery Speaker", "Office"]
def test_pull_merges_hub_cards                   # fetch patched
def test_failed_pull_changes_nothing             # fetch raises HubUnavailableError -> 502, /api/cards unchanged
```

- [ ] **Step 2:** Run `venv/bin/python -m pytest tests/test_dev_server.py -v`. Expected: FAIL, no module.
- [ ] **Step 3: Implement.** `dev_server.py` sets `os.environ["NODE_ENV"] = "development"` before importing `main`, always builds the reader in mock mode, and reads its module constants when `create_dev_app` runs. After `select` returns, the `PUT` route sets `services.integration.current_card_id = None`. Blocking hub calls go through `asyncio.to_thread`.
- [ ] **Step 4:** In `dev.sh`, start `dev_server:app` on dev machines and keep `main:app` on the Pi. Print `http://localhost:5173/dev.html` as the page to open on dev machines. Create the session file with `mktemp`, export `DEV_SESSION_FILE`, and delete the file in `cleanup`. Add the two settings to `.env.example`, marked as used only by the dev server.
- [ ] **Step 5:** Run `venv/bin/python -m pytest` and `bash -n ../dev.sh`. Expected: all pass, no output from `bash -n`.
- [ ] **Step 6:** Commit: `Add a dev server that simulates the hub`.

### Task 7: Dev page

**Files:** Create `frontend/dev.html` and, in `frontend/src/dev/`, `main.tsx`, `dev.css`, `api.ts`, `DevPage.tsx`, `AppPreview.tsx`, `SpeakerPicker.tsx`, `CardList.tsx`, `CardForm.tsx`, `TapStatus.tsx`. Modify `frontend/src/types/websocket.ts`, `frontend/package.json`, `frontend/.env.example`, `README.md`.

**Interfaces — consumes:** Task 6's API, `/api/cards`, and `webSocketClient`.

**Produces (`api.ts`):** one typed function per request, against `VITE_API_URL` (default `http://localhost:8765`). Failed requests throw an `Error` carrying the reply's `detail`, or "Can't reach the dev server" when there is no reply. `Card` is `{ id: string; type: string; data: string | object; name: string | null }`.

```
┌──────────────────────────┬─ Speaker [None ▾] [↻] ────┐
│                          ├─ Cards [Pull from hub] ───┤
│   iframe of "/"          │ Moana      [Tap][Edit][✕] │
│                          │ [+ Add card]              │
│   last tap result        │                           │
└──────────────────────────┴───────────────────────────┘
```

There is no frontend test runner and this plan doesn't add one. The checks in Steps 6 and 7 are the tests.

- [ ] **Step 1:** Run `npm install --save-dev @tanstack/react-query@^5`. It is a dev dependency because only the dev page uses it.
- [ ] **Step 2: Preview.** `AppPreview` renders `<iframe src="/">` at 1280x720 and scales it with a CSS transform to fit its container, never above 1, using a `ResizeObserver`. `dev.css` imports Tailwind; the page must not import `index.css`, which turns off scrolling.
- [ ] **Step 3: Speaker.** The options are None, the discovered speakers, and the current one if discovery missed it. Refetch `/dev/speaker` every 2 seconds, so the page recovers by itself after a backend reload. Choosing a speaker with `needsConfirmation` shows "Nursery Speaker will play out loud in that room." (using its name) with Switch and Cancel buttons inside the page, and sends `confirmed: true` only from Switch. Show "Looking for {name}…" while a selected speaker isn't reachable.
- [ ] **Step 4: Cards.** The list shows the name, or the ID if there is none, and scrolls. The form has a name and a "Link or Sonos favorite name" field, both required and trimmed. A new card has type `sonos` and the ID `Date.now().toString()`; editing keeps the ID and type. Edit is disabled for cards whose data is an object. Refetch the list after every change, and show any failed request's message beside the control that caused it.
- [ ] **Step 5: Tap result.** Add the optional fields the backend already sends to `CardReadMessage`: `name`, `error`, `ignored`, `reason`. `TapStatus` shows the latest of: "Tapped {name}", "{name}: already playing", "Card {id} isn't registered", or the text of an `error` message. Below it: "Tapping the same card again within about 2 seconds does nothing, as on the hub."
- [ ] **Step 6: Static checks.** Run `npm run lint && npm run format:check && npm run type-check && npm run build`. Expected: no errors. Then `ls dist` shows no `dev.html`, and `grep -rl "dev/speaker" dist` prints nothing.
- [ ] **Step 7: Browser checks, speaker on None throughout.** Start `./dev.sh`, open `http://localhost:5173/dev.html` and confirm each:
  - The clock shows, undistorted, and rescales with the window.
  - Pull from hub gives 15 or more cards.
  - Tapping a card brings up the playback screen with its name. Clicking pause, next, volume and the close button inside the preview works, and close returns to the clock.
  - Adding, editing, tapping and removing a card works and survives a page reload.
  - Choosing Nursery Speaker asks first, and Cancel leaves None selected. **Do not press Switch.**
  - A card with object data, added to `card-mappings.json` by hand, is listed with Edit disabled. Remove it afterwards.
  - While a card plays on None, `touch backend/main.py`: after the reload the same track is showing, and taps still work.
  - Restarting `./dev.sh` goes back to None and the clock.
  - With the backend stopped, the page says it can't reach the dev server.
- [ ] **Step 8:** Update `README.md`: the dev page in Quick Start and Development Workflow, the two new settings, the new files, and what survives a backend reload.
- [ ] **Step 9:** Commit: `Add a dev page that stands in for the hub`.
- [ ] **Step 10: Real speaker, only with Zak's go-ahead at that moment.** Ask which speaker is fine to use (never the Nursery Speaker). Select it, tap one card, check that it plays and the preview shows the real track and artwork, then stop it from the preview.

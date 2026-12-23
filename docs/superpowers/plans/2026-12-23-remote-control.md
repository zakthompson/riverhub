# Remote Control and Feature Switches Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A phone page at `http://riverhub.local:8765/remote` that manages and taps cards, controls playback and switches features on and off.

**Architecture:** A `FeatureService` holds the feature list and saved choices. `IntegrationService` is the only place that enforces them, for real taps, remote taps and playback commands. The phone page is a second Vite entry that shares the WebSocket client, hooks and card form with the hub's screen and the dev page. Every page talks to the address it was loaded from; in development Vite proxies to the backend.

**Tech Stack:** Python/FastAPI, SoCo, React, TypeScript, Vite, Tailwind, TanStack Query (moves from dev dependency to dependency).

**Spec:** `docs/superpowers/specs/2026-12-23-remote-control-design.md`

## Global Constraints

- **River is asleep. Never select, command or play on the Nursery Speaker.** Tests use fakes; browser checks use "None". The Office speaker is allowed, quietly and briefly.
- Never contact, deploy to or restart the Pi, except read-only `GET /api/cards`.
- `main.py`, `services/` and `lib/` stay Python 3.9 compatible.
- The hub's screen never loads the phone page's code. `vite build` never includes the dev page. `main:app` exposes no `/dev` route.
- Music: ID `music`, owns `sonos` cards, defaults to on. Later features default to off.
- Turning a feature off always takes effect, even if saving or stopping the speaker fails.
- Follow `CLAUDE.md`. Commit messages carry no attribution lines.
- Backend commands run in `backend/`, frontend commands in `frontend/`. Work on `feature/remote-control`.

## Review Focus

1. **Music is turned off while a tap is still starting a playlist.** It must end up stopped, and a tap waiting behind it must do nothing. (Task 2)
2. **The stop fails although the speaker looked reachable** (a WiFi blip). It must be retried when the speaker next reports in, not forgotten. (Task 2)
3. **The settings file is corrupt or names a feature that no longer exists.** The hub must still start, using defaults. (Task 1)
4. **A new version is deployed while the phone has the old page cached.** The page must not come up blank because it asks for deleted files. (Task 3)
5. **A phone wakes after hours asleep.** No old song or controls may be shown as live. (Tasks 2 and 4)

## Files

| File | Responsibility |
|---|---|
| `backend/services/feature_service.py` | Feature list, defaults, saved choices |
| `backend/services/integration_service.py` | Enforce switches, remote taps, stop Music |
| `backend/services/sonos_service.py` | Stop also works for a grouped follower |
| `backend/main.py` | Feature and tap endpoints, `/remote`, same-origin check |
| `backend/dev_server.py`, `backend/dev/routes.py` | Settings file; forget a pending stop on speaker switch |
| `frontend/src/services/api.ts` | HTTP calls shared by the dev and phone pages |
| `frontend/src/hooks/useHubState.ts` | Speaker state and features (replaces `useSonosState`) |
| `frontend/src/hooks/usePlaybackControls.ts` | Playback commands with optimistic values |
| `frontend/src/components/{Icon,CardForm,ErrorText}.tsx`, `frontend/src/controls.css` | Shared UI |
| `frontend/remote.html`, `frontend/src/remote/*` | The phone page |

---

### Task 1: Feature list and saved choices

**Files:** Create `backend/services/feature_service.py`. Test: `backend/tests/test_feature_service.py`. Modify `.gitignore`, `sync.sh`, `backend/.env.example`.

**Interfaces — produces:**

```python
MUSIC = "music"

@dataclass(frozen=True)
class Feature:
    id: str
    name: str
    description: str
    card_types: FrozenSet[str] = frozenset()
    enabled_by_default: bool = False

FEATURES: Tuple[Feature, ...]   # Music: "Cards that play music, and the playback controls"

class FeatureService:
    def __init__(self, settings_file: str, features: Sequence[Feature] = FEATURES)
    def load(self) -> None                       # never raises
    def is_enabled(self, feature_id: str) -> bool        # KeyError if unknown
    def set_enabled(self, feature_id: str, enabled: bool) -> None
        # KeyError if unknown; applies first, then saves, so OSError leaves it applied
    def disabled_feature_for(self, card_type: str) -> Optional[Feature]
    def describe(self) -> List[Dict[str, Any]]   # id, name, description, enabled, cardTypes
```

File format: `{"features": {"music": false}}`, written to a temporary file and swapped in with `os.replace`.

- [ ] **Step 1: Write failing tests:** Music is on without a file; a second feature with no `enabled_by_default` is off; a choice survives a new `FeatureService` on the same file; `disabled_feature_for("sonos")` is `None` while on and Music while off, and `None` for an unowned type; unknown ID raises `KeyError`; corrupt JSON, a list, a non-boolean value and an unknown feature all load as defaults; `set_enabled` to an unwritable path raises `OSError` and still reports off.
- [ ] **Step 2:** `venv/bin/python -m pytest tests/test_feature_service.py` fails on import.
- [ ] **Step 3:** Implement. Ignore `backend/settings.json` in git, protect and exclude it in `sync.sh` as `card-mappings.json` is, and add `SETTINGS_FILE=settings.json` to `.env.example`.
- [ ] **Step 4:** Tests pass. **Step 5:** Commit "Add feature switches that are saved on the hub".

### Task 2: Enforce the switches

**Files:** Modify `backend/services/integration_service.py`, `sonos_service.py`, `rfid_service.py` (callback type), `backend/dev/routes.py`. Tests: `test_integration_service.py`, `test_sonos_service.py`.

**Interfaces — consumes:** Task 1. **Produces:**

```python
@dataclass(frozen=True)
class TapResult:
    ok: bool
    message: str     # shown as is on the phone

class IntegrationService:
    def __init__(self, rfid, sonos, card_mappings, features, ws_manager)
    async def handle_card_read(self, card_id: str, data: str = "") -> TapResult
    async def set_feature(self, feature_id: str, enabled: bool) -> List[str]   # warnings for the phone
    async def send_current_state(self, websocket: WebSocket) -> None
    def forget_playback(self) -> None   # dev speaker switch: drops the current card and any pending stop
```

WebSocket message: `{"type": "features", "features": FeatureService.describe()}`, sent on connecting (followed by the last `sonos_state`, if any) and on every change.

Behaviour the tests pin:

- Taps run one at a time under an `asyncio.Lock`. The feature check happens inside it.
- A blocked tap broadcasts `card_read` with `"ignored": True, "reason": "Music is off"`, calls no speaker method, and returns `TapResult(False, "Music is off")`.
- `set_feature("music", False)` applies the switch, then at the same time broadcasts it and stops the speaker. The stop waits for the tap lock, and is skipped if Music is back on by then.
- Any failed stop is kept pending, returns the warning `"Couldn't stop the speaker. It will be stopped as soon as it's back."`, and is retried on each reachable `sonos_state` until it works. Turning Music on clears it.
- A failed save returns `"Couldn't save this, so it will be undone when the hub restarts."`
- `sonos_*` WebSocket messages raise `Music is off` to the sender while Music is off. `write_request` still works.
- `SonosService._stop` leaves the group first when the speaker isn't the coordinator (share the check with `_prepare_queue`).

- [ ] **Step 1: Write failing tests**, one per line above, including: a tap blocked in `play_url` by an `asyncio.Event` while `set_feature` runs and a second tap waits (final state stopped, second card never played); `stop` raising once then succeeding on the next reachable state and not being called a third time; an unreachable state not triggering the retry; Music turned back on before the speaker returns (no stop).
- [ ] **Step 2:** They fail. **Step 3:** Implement. **Step 4:** All backend tests pass.
- [ ] **Step 5:** Commit "Make cards and playback respect the Music switch".

### Task 3: HTTP API and serving the phone page

**Files:** Modify `backend/main.py`, `backend/dev_server.py`. Tests: `test_main.py`, `test_dev_server.py`.

**Interfaces — produces:**

| Request | Response |
|---|---|
| `POST /api/cards/{id}/tap` | `{"ok": bool, "message": str}` |
| `GET /api/features` | `{"features": [...]}` |
| `PUT /api/features/{id}` with `{"enabled": bool}` | `{"features": [...], "warnings": [str]}`, or 404 |
| `GET /remote` | `remote.html` |

- `create_app` gains `settings_file: str = SETTINGS_FILE`; `Services` gains `features`.
- `require_same_origin(connection: HTTPConnection)` guards the whole router: an `Origin` header whose host and port differ from `Host` gets a 403 (WebSocket: close code 1008). No `Origin` header is allowed, so curl keeps working.
- The CORS middleware goes, since development uses Vite's proxy.
- HTML responses carry `Cache-Control: no-cache`.

- [ ] **Step 1: Write failing tests** for each row, a foreign origin being refused on the tap, a feature change and `/ws`, a matching origin being accepted, `/remote` and `/` serving different files with `no-cache` (call `serve_frontend` on a `tmp_path` build), Music staying off after an app restart, and a dev-server tap doing nothing while Music is off.
- [ ] **Step 2:** They fail. **Step 3:** Implement. **Step 4:** All backend tests pass.
- [ ] **Step 5:** Commit "Add remote tap and feature endpoints".

### Task 4: Shared frontend pieces and the hub's screen

**Files:** Create `frontend/src/services/api.ts`, `hooks/useHubState.ts`, `hooks/usePlaybackControls.ts`, `components/Icon.tsx`, `controls.css`. Move `CardForm`, `ErrorText` from `src/dev/` to `src/components/`. Delete `hooks/useSonosState.ts`, `frontend/.env.example`. Modify `App.tsx`, `MediaControls.tsx`, `services/websocket.ts`, `types/websocket.ts`, `src/dev/*`, `vite.config.ts`, `package.json`.

**Interfaces — produces:**

```ts
// types/websocket.ts
interface Feature { id: string; name: string; description: string; enabled: boolean; cardTypes: string[] }
interface FeaturesMessage { type: 'features'; features: Feature[] }

// services/api.ts
interface Card { id: string; type: string; data: string | object; name: string | null }
request<T>(path, method?, body?): Promise<T>     // relative URLs; "Can't reach the hub"
getCards(); saveCard(card); deleteCard(id)
tapCard(id): Promise<{ ok: boolean; message: string }>
setFeature({ id, enabled }): Promise<{ features: Feature[]; warnings: string[] }>

// hooks
useHubState(): { speaker: SonosStateMessage | null; features: Feature[] | null }
usePlaybackControls(state: SonosStateMessage):
  { isPlaying, volume, togglePlay, stop, next, previous, changeVolume(delta) }

// components
Icon({ name, className })
CardForm({ card, onSave, onCancel })   // card: Partial<Card> with an optional id
```

- `useHubState` clears both values on disconnect, when stale, and when the page becomes visible again, at which point it also reconnects at once.
- Hub's screen: `features` unknown or speaker unreachable shows the clock with the icon; Music off shows the clock alone.
- `CardForm` hides a `url:` or `title:` prefix. If the field is unchanged it saves the original data exactly; otherwise it saves the text as typed, which the backend already interprets.
- `vite.config.ts`: inputs `index.html` and `remote.html`; `server.host: true`; `allowedHosts: ['.local']`; proxy `/api`, `/health`, `/dev/` (with the slash, so `/dev.html` isn't caught) and `/ws` (`ws: true`) to `http://localhost:8765`. Origin and host are passed through unchanged.
- Dev page: `TapStatus` shows `reason`; a "Tap unknown card" button taps a made-up ID.

- [ ] **Step 1:** Implement. **Step 2:** `npm run lint`, `type-check`, `format:check` and `build` pass.
- [ ] **Step 3:** In a browser with `./dev.sh` on None, the dev page still pulls, adds, edits, taps and plays. `PUT /api/features/music` returns the preview to a plain clock at once, and back on resumes nothing.
- [ ] **Step 4:** Commit "Share frontend pieces and hide playback when Music is off".

### Task 5: The phone page

**Files:** Create `frontend/remote.html`, `frontend/src/remote/{main,RemotePage,NowPlaying,CardList,AddCard,EditCard,Settings,Sheet}.tsx`, `remote.css`.

- `Sheet` wraps a native `<dialog>`, so Android's back gesture and Escape close it. Settings, Add and Edit use it.
- Touch targets are at least 44px. Fields use 16px text, so iOS doesn't zoom.
- Cards are sorted by name. Card, playback and settings behaviour is as in the spec.
- One status line shows tap results and playback errors, and clears after 5 seconds.
- With `features` unknown, the page says "Connecting to the hub…" in place of the controls.

- [ ] **Step 1:** Implement. **Step 2:** Lint, types, format and build pass; `dist/index.html` references none of the phone page's own chunks.
- [ ] **Step 3: Browser checks at 390x844 on None:** play, pause, stop, skip, volume; tap, and tap again while playing; add via unknown card, both waiting and unprompted; a registered card while waiting; rename a `url:` card and confirm its data is unchanged; delete with confirmation; Music off mid-song, then real and remote taps; backend stopped and restarted; a long card name; no cards.
- [ ] **Step 4:** Repeat the main path on a production build (`NODE_ENV=production`, mock reader) at `/remote`.
- [ ] **Step 5:** Commit "Add a phone page for cards, playback and settings".

### Task 6: Documentation, real speaker check and review

- [ ] **Step 1:** Update `README.md`, `PRODUCTION.md` and `CARD-MAPPINGS.md`: the phone page, feature switches and how to add one, tap endpoint, removed `VITE_*` variables, settings file. `dev.sh` prints how to open the phone page.
- [ ] **Step 2:** On the Office speaker at low volume: tap, then Music off mid-song. Restore its volume afterwards.
- [ ] **Step 3:** Fresh reviewer on the whole branch; fix what it finds and rerun every check.
- [ ] **Step 4:** Commit. Leave the branch unmerged and the Pi untouched for Zak's morning test.

# RiverHub

A smart room dashboard for young children that plays music using RFID cards.

Tap an RFID card, and RiverHub reads the playlist URL, plays it on a Sonos speaker, and displays media controls on screen. When idle, it shows a playful clock.

## Project Status

**Current Phase:** MVP complete ✅
- ✅ Pure Python backend with FastAPI
- ✅ Python RFID service (direct import, no subprocess)
- ✅ Sonos integration with SoCo library (real-time state polling)
- ✅ WebSocket communication (backend ↔ frontend)
- ✅ HTTP API for cards and favorites
- ✅ Universal development script (Pi + dev machine)
- ✅ Media controls and clock UI
- ✅ Kiosk deployment, speaker outage detection and recovery
- ✅ Morning and night routines (switched off until turned on in Settings)

## Quick Start

### Production Deployment (Kiosk Mode on Pi)

**One command installs everything:**
```bash
./install-kiosk.sh
```

This installs RiverHub as a systemd service that:
- Starts automatically on boot
- Opens Chromium in fullscreen kiosk mode
- Auto-restarts on failure

See **[PRODUCTION.md](./PRODUCTION.md)** for complete deployment guide.

### Universal Development (Works on Pi AND Dev Machine)

**One command starts everything:**
```bash
./dev.sh
```

**What it does:**
- Auto-detects your platform (Raspberry Pi vs dev machine)
- On the Pi, runs the real app with real RFID hardware
- On a dev machine, simulates the hub (see [Dev Page](#dev-page))
- Hot reloads Python backend changes automatically (uvicorn)
- Starts backend (Python FastAPI)
- Starts frontend dev server (Vite)

Access at:
- **Dev page:** http://localhost:5173/dev.html (dev machine only)
- **Frontend:** http://localhost:5173
- **Backend:** http://localhost:8765
- **Health Check:** http://localhost:8765/health

### Dev Page

On a dev machine, `./dev.sh` serves a page that stands in for the hub, so you can
work without the Pi, the cards or a speaker: http://localhost:5173/dev.html

- **Preview:** the real app at the hub's 1280x720, scaled to fit. Clicks are taps, and
  dragging is swiping.
- **Speaker:** any Sonos speaker in the house, or None, which pretends to play.
  Speakers in `PROTECTED_SPEAKERS` need confirmation, and nothing plays on a
  speaker that is grouped with one.
- **Features:** the same switches as the phone page's Settings, saved only on your
  machine. The phone page, linked beside them, edits the routines.
- **Cards:** pull them from the real hub, or add, edit and remove your own. Changes
  are saved to your local `backend/card-mappings.json` and never sent to the hub.
- **Tap:** goes through the same code as a real card, and really plays if a speaker
  is selected.

Each run starts on None. Hot reloads keep the chosen speaker, and with None they
also keep the simulated track and volume. Neither the page nor its API
(`backend/dev_server.py`) runs on the hub.

### Phone Page

Open http://riverhub.local:8765/remote on a phone connected to the home network to:

- **Control playback:** play, pause, stop, skip and volume.
- **Manage cards:** edit, delete, or add one. To add a card, tap it on the hub when
  asked, because only the hub's reader can see its ID.
- **Tap a card remotely.** It does exactly what a real tap does.
- **Set up routines:** choose each one's items and drag them into order.
- **Switch features on and off** in Settings (see [Feature Switches](#feature-switches)).
- **Change the speaker** in Settings. The hub stops the music on the old speaker, and
  keeps using the new one after a restart. The page's header shows which one is in use.

There is no login: anyone on the network can open it. Other websites can't send it
commands.

In development it is at http://localhost:5173/remote.html. To try it on a phone, use
the "Network" address that Vite prints, followed by `/remote.html`. There it also offers
the simulated speaker, but not the `PROTECTED_SPEAKERS`, and forgets the choice when
`./dev.sh` stops.

### Routines

With Routines switched on, a dock under the clock opens two checklists, Morning and
Night. River checks off picture cards one at a time: tap to check, "Skip for now" or
swipe to move on. Skipped cards come round again, and checking them all ends in a
celebration. Only the back arrow leaves, and it resets the routine.

The phone page decides which items each routine has. They are saved in
`backend/settings.json` as IDs. A change applies the next time a routine is started.

To add an item, put a 256x256 PNG in `frontend/src/routines/images/` and add it to
`ITEMS` in `frontend/src/routines/items.ts`. The pictures' license is beside them.

### Feature Switches

A feature that is off does nothing: its cards are ignored, whether tapped on the hub
or from a phone, and its controls are hidden. Turning Music off also stops whatever
is playing. Choices are saved on the hub in `backend/settings.json`.

To add a feature:

1. Add it to `FEATURES` in `backend/services/feature_service.py`, with the card types
   it owns. It starts off unless `enabled_by_default` is set, so deploying it changes
   nothing for River.
2. Handle its card types in `IntegrationService.execute_card_action()`. Taps are
   already blocked while it is off.
3. Hide its UI with `isFeatureOn(features, 'your-id')`, using `features` from
   `useHubState()`.

It then appears in Settings by itself.

### Tests

```bash
cd backend && venv/bin/python -m pytest
cd frontend && npm test
```

### Remote Development (Optional)

For testing with real RFID hardware while coding on your dev machine:

**On dev machine:**
```bash
./sync.sh  # Watches and syncs changes to Pi in real-time
```

**On Pi:**
```bash
./dev.sh   # Auto-reloads on changes
```

This allows manual testing with real RFID cards without constant committing/pulling.

## Documentation

- **[CLAUDE.md](./CLAUDE.md)** - Project overview and development principles
- **[PLAN.md](./PLAN.md)** - Implementation plan with phases and architecture details
- **[PRODUCTION.md](./PRODUCTION.md)** - Production deployment and kiosk mode guide
- **[backend/CARD-MAPPINGS.md](./backend/CARD-MAPPINGS.md)** - Card mapping system documentation

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│ Python Backend (FastAPI, port 8765)                     │
│                                                          │
│  ┌───────────┐    ┌────────────┐    ┌──────────────┐  │
│  │ WebSocket │◄──►│Integration │◄──►│Sonos Service │  │
│  │  Manager  │    │  Service   │    │  (SoCo lib)  │  │
│  │           │    │            │    │(polling 1.5s)│  │
│  └───────────┘    └─────┬──────┘    └──────────────┘  │
│                          │                              │
│                   ┌──────▼───────┐                      │
│                   │RFID Service  │                      │
│                   │(direct import│                      │
│                   │lib/rfid/)    │                      │
│                   └──────┬───────┘                      │
│                          │                              │
│  ┌────────────────┐      │       ┌──────────────┐      │
│  │Card Mapping   │◄─────┴──────►│HTTP API      │      │
│  │Service        │               │(/health,     │      │
│  │(JSON file)    │               │ /api/cards,  │      │
│  │               │               │ /api/fav...)│      │
│  └───────────────┘               └──────────────┘      │
└──────────────────────────┬─────────────────────────────┘
                           │              ↕
                       GPIO/SPI    WebSocket (HTTP)
                           │              ↕
                           ↓       React Frontend
                    RC522 RFID     ┌──────────────┐
                      Module       │- Sonos UI    │
                                   │- Card write  │
                                   │- Controls    │
                                   └──────────────┘
                                         ↓
                                   Sonos Speaker
```

**Key Principles:**
- **Python + FastAPI** handles: Sonos control (SoCo), RFID hardware, WebSocket server, HTTP API
- **Direct RFID import** no subprocess communication needed
- **React frontend** handles: UI, displaying Sonos state, user interactions
- **Integration Service** pattern: Reusable orchestration for future hardware (lights, sensors, etc.)
- **Pure Python** backend: Simpler deployment, single process, unified codebase

## Tech Stack

### Backend
- **Python 3.9+** - Primary runtime
- **FastAPI** - Modern async web framework
- **uvicorn** - ASGI server with hot reload
- **SoCo** - Sonos speaker control (local network)
- **python-dotenv** - Environment configuration
- **mfrc522** - RC522 RFID library (Pi only)
- **RPi.GPIO** - GPIO access (Pi only)

### Frontend
- **React** + **TypeScript**
- **Vite** - Build tool
- **Tailwind CSS** - Styling
- **TanStack Query** - Server state on the phone and dev pages
- **Vitest** - Unit tests

### Development
- **ESLint** + **Prettier** - Code quality
- **Husky** - Pre-commit hooks
- **watchexec** - File watching (sync.sh)
- **rsync** - Remote sync (dev machine → Pi)

## Features

### Implemented ✅
- RFID card reading (real RC522 + mock mode)
- Python FastAPI backend with async/await
- Sonos speaker integration with SoCo library
- Real-time Sonos state polling (1.5 second updates)
- WebSocket bidirectional communication
- Card read broadcasts to frontend
- Card writing via WebSocket (`write_request`; no UI yet)
- HTTP API for cards, favorites, feature switches and the speaker
- Sonos status display in UI
- Auto-reconnection with backoff
- Universal development script (Pi + dev machine)
- Hot reload with uvicorn
- Dev page that simulates the hub, cards and speaker

- Touch media controls and playful clock
- Speaker outage detection with automatic reconnection
- Phone page for cards, playback and settings
- Feature switches

## Development Workflow

### Starting Development

**Local or Pi:**
```bash
./dev.sh
```

That's it! The script auto-detects your platform and configures everything appropriately.

### Remote Development Workflow

If you want to code on your dev machine but test with real RFID hardware on the Pi:

1. **Dev machine:** Run `./sync.sh` to sync changes to Pi
2. **Pi:** Run `./dev.sh` to run the app with auto-reload
3. Code on dev machine, test on Pi in real-time

### Code Quality

All code must pass before committing:

**Frontend:**
```bash
cd frontend
npm run lint
npm run type-check
npm run build
```

**Backend:**
```bash
cd backend
python3 -m py_compile main.py services/*.py  # Syntax check
venv/bin/python -m pip install -r requirements-dev.txt
venv/bin/python -m pytest
```

Pre-commit hooks enforce the frontend lint, format and type checks. Run the backend tests yourself.

## Configuration

### Backend `.env`

```bash
# Server Configuration
PORT=8765
NODE_ENV=development              # 'development' or 'production'
STATIC_FILES=../frontend/dist    # Frontend build directory

# RFID Configuration
RFID_MODE=mock                    # 'mock' or 'real' (auto-set by dev.sh)
RFID_POLL_INTERVAL=0.5            # Card polling interval (seconds)
RFID_REMOVAL_SECONDS=2.0          # Unseen this long = card was lifted

# Sonos Configuration
SONOS_SPEAKER_NAME=Bedroom        # Used until one is chosen on the phone page
SONOS_POLL_INTERVAL=1.5           # Seconds between state polls
SONOS_REQUEST_TIMEOUT=5.0         # Seconds before a speaker request fails
SONOS_FAILURE_THRESHOLD=2         # Failed polls before "unreachable"
SONOS_RECONNECT_INTERVAL=5.0      # Seconds between reconnect attempts
SONOS_WAKE_ON_LAN=true            # Try to wake an unreachable speaker

# Card Mappings
CARD_MAPPINGS_FILE=card-mappings.json

# Feature switches and speaker, as chosen on the phone page
SETTINGS_FILE=settings.json

# Dev server only, ignored on the hub
HUB_URL=http://riverhub.local:8765   # Where "Pull from hub" reads cards
PROTECTED_SPEAKERS=Nursery Speaker   # Comma-separated, need confirmation

# Logging
LOG_LEVEL=info                    # Logging level
```

The frontend needs no configuration: every page talks to the address it was loaded
from. In development, Vite passes those requests on to the backend.

## Project Structure

```
riverhub/
├── backend/                      # Python backend
│   ├── main.py                   # FastAPI application entry point
│   ├── dev_server.py             # Dev entry point: main.py plus a simulated hub
│   ├── dev/                      # Simulated speaker, speaker switching, dev API
│   ├── services/                 # Service modules
│   │   ├── card_mapping_service.py   # Card configuration
│   │   ├── feature_service.py        # Feature switches
│   │   ├── settings_service.py       # Choices saved from the phone page
│   │   ├── sonos_service.py          # Sonos control (SoCo)
│   │   ├── rfid_service.py           # RFID reader integration
│   │   ├── websocket_service.py      # WebSocket manager
│   │   └── integration_service.py    # Orchestration layer
│   ├── lib/
│   │   └── rfid/                 # RFID hardware code
│   │       ├── reader.py         # Hardware abstraction
│   │       └── requirements-pi.txt   # Pi-specific deps
│   ├── requirements.txt          # Python dependencies
│   ├── card-mappings.json        # Card configuration data
│   ├── CARD-MAPPINGS.md          # Card mapping docs
│   └── .env.example              # Environment template
│
├── frontend/                     # React frontend
│   ├── dev.html                  # Dev page (not part of the production build)
│   ├── remote.html               # Phone page, served at /remote
│   ├── src/
│   │   ├── dev/                  # Dev page components
│   │   ├── remote/               # Phone page components
│   │   ├── components/           # Hub screen and shared components
│   │   ├── hooks/                # useHubState, usePlaybackControls, ...
│   │   ├── services/             # WebSocket client and HTTP API
│   │   ├── types/                # TypeScript types
│   │   └── App.tsx
│   └── package.json
│
├── dev.sh                        # Universal dev script
├── sync.sh                       # Remote dev sync
├── PLAN.md                       # Implementation plan
└── CLAUDE.md                     # Development principles
```

## Contributing

This is a personal project, but follows strict coding standards:

1. **Aggressive Simplicity** - Always prefer the simplest solution
2. **DRY** - Don't repeat yourself
3. **Functional Style** - Pure functions where possible
4. **Zero Tolerance** - No broken code, no linting errors
5. **Production Quality** - Robust error handling, secure code

See [CLAUDE.md](./CLAUDE.md) for complete guidelines.

## Hardware

### RC522 RFID Module

Wiring to Raspberry Pi:
- Uses SPI interface
- Connect to 3.3V (NOT 5V!)
- Standard pinout compatible with most RC522 modules

### Sonos Speaker

- Must be on the same local network as the Pi
- Choose it on the [phone page](#phone-page), or set `SONOS_SPEAKER_NAME` in `backend/.env`
- No OAuth required (uses local network discovery)

### Tested Hardware
- Raspberry Pi 4 Model B (4GB)
- RC522 RFID Reader Module
- MIFARE Classic 1K cards
- Sonos speaker (any model with local network support)

## Troubleshooting

### Backend won't start

Check the logs:
```bash
cd backend
venv/bin/uvicorn main:app --reload --port 8765
```

Common issues:
- Python 3.9+ not installed
- Missing dependencies: `cd backend && python3 -m venv venv && venv/bin/pip install -r requirements.txt`
- On Pi: Missing hardware deps: `venv/bin/pip install -r lib/rfid/requirements-pi.txt`
- Port 8765 already in use

### Sonos not connecting

1. Check the speaker in the [phone page](#phone-page)'s Settings. One chosen there is
   used instead of `SONOS_SPEAKER_NAME` in `backend/.env`
2. Ensure Pi and Sonos are on the same network
3. Check backend logs for discovery errors
4. Visit http://localhost:8765/health to see Sonos connection status

### Speaker keeps dropping off the network

While the speaker is unreachable the screen shows the clock with a small
crossed-out speaker in the corner, and tapped cards do nothing. Cards work again,
including the last one played, as soon as the icon disappears.

See when and for how long it happened:
```bash
sudo journalctl -u riverhub | grep -E "Lost contact|Connected to"
```

### RFID not working on Pi

1. Ensure `RFID_MODE=real` in `backend/.env`
2. Check SPI is enabled: `sudo raspi-config` → Interface Options → SPI
3. Check wiring (3.3V, not 5V!)
4. Check hardware dependencies installed: `cd backend && venv/bin/pip install -r lib/rfid/requirements-pi.txt`
5. Check permissions: User must be in `gpio` and `spi` groups

### Dev script won't start

1. Make executable: `chmod +x dev.sh`
2. Check Python 3.9+ installed: `python3 --version`
3. Check Node.js installed (for frontend): `node --version`
4. Check npm installed (for frontend): `npm --version`
5. Ensure virtual environment can be created: `python3 -m venv --help`

## License

Private project - All rights reserved.

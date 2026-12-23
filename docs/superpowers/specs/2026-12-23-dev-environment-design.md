# Dev environment design

Status: approved by Zak, 2026-12-23

## Intent

Build and test RiverHub features on a Mac without the Pi, the RFID cards or a
speaker within reach.

## Goals

- Show the real web app at the hub's screen size (1280x720), scaled to fit, with
  clicks acting as taps.
- Choose any Sonos speaker in the house, or "None", while running.
- Pull the card list from the real hub.
- Add, edit and remove cards by hand.
- Tap any card with one button. With a real speaker selected, the music really
  plays and the preview shows it.
- With "None" selected, behave as though a speaker were there.

## Non-goals

- Changing cards on the real hub. Pulling is read-only.
- Real track lists or artwork for the pretend speaker.
- A card management UI for the hub itself.

## Anti-goals

- Any test control being loaded or reachable on the hub.
- Waking River: the Nursery Speaker must never play from a stray click.

## Constraints

- The hub serves its cards at `http://riverhub.local:8765/api/cards`.
- `dev.sh` still runs the real app with real RFID hardware on the Pi.
- The Pi's `riverhub` service is not restarted as part of this work.

## Approaches

1. **Separate dev-only backend entry point plus a dev page (chosen).** Reuses the
   real services and swaps in a simulated card reader and a switchable speaker.
   Test code stays off the hub's startup path.
2. **Test controls in the main app behind a setting.** Less wiring, but ships
   them to the hub, one wrong setting away from being live.
3. **A separate server in front of the backend**, restarting it for each speaker
   change. Leaves the backend untouched, but is slower and has more moving parts.

Zak approved approach 1 along with the design.

## Design

- **Start:** `./dev.sh` on a Mac starts the dev backend and the frontend. The dev
  page embeds the unmodified app in a 1280x720 frame.
- **Taps:** a tap goes through the simulated reader and the normal polling path.
  A repeat tap within about 2 seconds is ignored, as on the hub. This replaces
  the mock reader that taps made-up cards every 5 seconds.
- **Speaker:** each `./dev.sh` run starts on None. Choosing a protected speaker (Nursery
  Speaker by default, configurable) asks for confirmation, and the backend
  rejects the change without it.
- **None:** a pretend speaker supporting play, pause, next, previous, stop and
  volume. It shows the card's name with made-up tracks.
- **Reloads:** backend files change often, so a hot reload keeps the chosen
  speaker (including a protected one already confirmed in this run) and the
  pretend speaker's track, playback state and volume. Reloading never sends the
  speaker a command. (Zak's request, 2026-12-23)
- **Cards:** edits are saved only on the Mac. A pull adds and updates the hub's
  cards and keeps any others in the local list.
- **Errors:** an unreachable hub, a failed card save or a missing speaker shows a
  message on the dev page.

## Calls made while writing this up

- Switching speakers sends nothing to the old one, so its music keeps playing.
- A card deleted on the hub stays in the local list after a pull, since it can't
  be told apart from one added by hand.
- The hub address, protected speakers and similar values are environment
  variables with working defaults.

## Left to the builder

Module layout, endpoint names, page styling and how the speaker swap is wired.

# Remote control and feature switches design

Status: approved by Zak, 2026-12-23

"The hub" is the Raspberry Pi in River's room. "The hub's screen" is its
touchscreen, which River uses. "The phone page" is what this adds, for Zak.

## Intent

Zak wants to manage River's cards and music from a phone, on the home network.

The settings panel matters most for what comes next. Zak will be adding features
over the coming days and wants to try them on the real hub before River has
access. Turning Music off is a rare case: late at night, when it is keeping River
awake instead of helping her sleep.

## Goals

- Open one address on a phone and control the hub, with no app or login.
- Add, edit and delete cards.
- Tap a card remotely, with the same result as a real tap.
- See what is playing, with play, pause, stop, skip back, skip forward and volume.
- Switch features on and off. Music is the first and only one, and starts on.
- Make the next feature cheap to put behind a switch.

## Non-goals

- Access from outside the home network.
- Logins or permissions. The hub's card API is already open to the home network.
- Browsing or searching for music. A card takes a link or a Sonos favorite's name.
- Schedules, such as turning Music off at bedtime.
- Any other feature, or a general plugin system.

## Anti-goals

- Music starting by itself, or carrying on after Music is turned off.
- An unfinished feature reaching River because it was deployed.
- Card management being reachable from the hub's screen.

## Constraints

- Only the hub's reader can see a new card's ID. The hub already announces
  unknown cards to every connected page (`card_read` with an error).
- Pages currently connect to `localhost` by default, which on a phone is the
  phone. The phone page must use the address it was loaded from.
- `sync.sh` deletes files on the hub that aren't in the repo, unless protected.
- The dev page's tap goes through a simulated reader and stays off the hub. The
  remote tap is a separate, real feature.
- Other websites open in a browser at home must not be able to trigger the new
  endpoints.
- Never test on the Nursery Speaker or restart the hub's services without asking.

## Approaches

1. **Separate phone page, with a short feature list on the hub (chosen by Zak).**
   The page is its own build entry, like the dev page. It costs a second page to
   build and serve, but the hub's screen never loads its code.
2. **Same feature list, one app for both screens.** Less setup, but the hub's
   screen would load card management, and phone changes could break it.
3. **Each feature as a self-contained module** with its own card types, controls
   and settings. Tidiest with many features, but designed around one example.
   Worth revisiting after two or three real ones.

## Design

### Phone page

Served by the hub at `http://riverhub.local:8765/remote`. One scrolling page for
a phone held upright, with settings behind a gear:

    +------------------------------+
    | RiverHub                  ⚙  |
    |                              |
    | [art] How Far I'll Go        |
    |       Auli'i Cravalho        |
    |    ⏮     ⏸     ⏹     ⏭      |
    |    −     Volume 14%     +    |
    |                              |
    | Cards                 + Add  |
    | Anastasia        Tap    Edit |
    | Calm River       Tap    Edit |
    | Moana            Tap    Edit |
    +------------------------------+

    +------------------------------+
    | ‹ Settings                   |
    |                              |
    | Music                  [on]  |
    | Cards that play music, and   |
    | the playback controls        |
    +------------------------------+

- **Nothing playing:** the controls shrink to a line saying so.
- **Speaker unreachable:** a line says so in place of the controls.
- **Phone unlocked again:** the page is current within a few seconds, or says it
  is reconnecting. It never shows old controls as if they were live.
- **Errors:** a failed save, tap or command shows a message.

### Cards

- **Add:** the page asks for the new card to be tapped on the hub, then opens the
  form with its ID filled in. If the card is already registered, it says which one
  it is, and the card plays as usual. An unknown card tapped at any other time while the page is open also
  offers to be added.
- **Edit:** name, and link or favorite. The stored `url:` and `title:` prefixes
  are never shown, and editing doesn't change what they mean. Delete is in here
  and asks for confirmation.
- **Tap:** runs the same code as a real tap, including ignoring the card that is
  already playing. The page shows the outcome.
- Cards whose feature is off stay listed and editable. Their Tap button is
  disabled and says why.

### Features

- The backend holds one list of features. Each has an ID, a name, a description,
  a default and the card types it owns. Music owns `sonos` cards and defaults to
  on. Every later feature should default to off.
- One check in the shared tap path covers real and remote taps. A card whose
  feature is off does nothing, and the hub's screen shows nothing.
- Choices are saved in a file on the hub, separate from the cards. It is
  git-ignored, protected in `sync.sh`, and its path is configurable. A feature
  missing from the file uses its default.
- Connected pages receive the current switches on connecting and on every change,
  so both screens update at once.

### Turning Music off

- Playback stops and the queue is cleared, as with today's stop button. A tap in
  progress must also end up stopped.
- If the speaker follows another one in a Sonos group, it leaves the group first,
  because it would refuse the stop. If it leads the group, the whole group stops.
- The hub's screen shows only the clock: no controls and no speaker icon. The
  phone page hides its playback controls.
- The hub refuses playback commands from any page.
- If the speaker can't be reached, Music still turns off, the phone says the
  speaker couldn't be stopped, and the hub stops it once when it reconnects.
- If the choice can't be saved, it still applies until the hub restarts, and the
  phone shows the error.
- Turning Music back on resumes nothing.

### Speaker (added after Zak's first look)

- The phone page always shows which speaker the hub uses, and Settings can change it.
  The choice survives a restart and replaces `SONOS_SPEAKER_NAME`.
- A speaker that can't be found changes nothing.
- Music on the old speaker is stopped, because the hub could no longer control it.
  If it can't be stopped, the phone says so. Nothing starts on the new one.
- In development the phone page doesn't offer protected speakers, and the choice
  isn't saved.

### Development

- The phone page works against `./dev.sh` with the simulated speaker, both in the
  Mac's browser and from a phone on the same network.
- The dev page can tap an unknown card, so adding one can be tried without a
  reader.

## Calls made while writing this up

- Volume uses − and + in the hub's small steps, not a slider, so a slip can't make
  the room loud.
- With Music off, music started from the Sonos app is left alone, and the hub
  still shows the clock. The switch controls the hub, not the speaker.
- A stop waiting for the speaker to return is forgotten if the hub restarts, or
  if Music is turned back on first.
- Remote taps don't ask for confirmation.

## Success

- Turning Music off mid-song stops it and brings back the clock. Real and remote
  taps then do nothing, including after a hub restart.
- A new card can be added start to finish with the phone and the hub.
- A second feature needs one new list entry, plus its own code and UI checks.

## Left to the builder

Module layout, endpoint and message names, file format, page styling, how the
page is built and served, and how the phone reaches the Mac's dev server.

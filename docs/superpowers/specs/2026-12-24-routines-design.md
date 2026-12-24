# Routines design

Status: approved by Zak, 2026-12-24 (in advance, as long as review raised no
questions for him, which it did not)

"The hub's screen" is the 1280x720 touchscreen in River's room. "The phone page"
is `/remote`, which Zak uses. "The dev page" is `/dev.html`, which only runs on
Zak's Mac.

## Intent

Mornings and bedtimes are the roughest parts of the family's day. River thrives
on structure, on seeing her progress and on being rewarded for success. Routines
walk her through each one a step at a time, modelled on the Skylight Buddy.

Zak will usually be nearby while she uses it.

## Goals

- A dock on the clock screen, holding one item for now: Routines.
- Two routines, Morning and Night, shown as big picture cards to check off.
- Progress that River can see, a small reward for every check and a big one at
  the end.
- Zak picks and orders each routine's items on the phone page.
- The whole thing sits behind a feature switch that starts off. The dev page can
  flip the switch too.

## Non-goals

- Adding, renaming or re-picturing items from the phone. The list is fixed in code.
- More routines, schedules, reminders, points or history.
- Following River's progress from the phone, or keeping it through a restart.
- Sounds. The hub has no speaker of its own, and the Sonos is for music.
- Other dock items.

## Anti-goals

- The clock looking any different. The dock goes in the empty space under it.
- River seeing any of this before Zak turns it on.
- The screen leaving a routine or the celebration by itself. There are no
  timeouts: only the back arrow leaves (or Zak turning Routines off).
- A tap that seems to do nothing, or a card that changes under her finger.

## Constraints

- The hub's screen is touch-only: no hover, no mouse, no keyboard. Fingers are
  small and imprecise.
- It runs on a Raspberry Pi 4 in Chromium 143, so animate only position, scale
  and opacity.
- The hub must work without internet access, so fonts and images are bundled.
- The hub serves built files only from `/assets`. Every other path returns the
  app itself, so images have to go through the build.
- The repo is public, so images need a license that allows redistribution.
- Never restart the hub's services or play anything on the real speaker without
  asking. Deploying is not part of this work.

## Approaches

1. **The hub's screen keeps track of progress (chosen by Zak: "Definitely 1").**
   The backend saves only the setup: which items, in which order. The screen
   copies the list when a routine starts and runs it alone. Taps are instant, a
   backend hiccup changes nothing, and going back simply discards the progress.
   A browser restart loses her place, and the phone can't follow along.
2. **The backend keeps track.** Progress survives a restart and the phone could
   show it, but every check becomes a round trip that can go wrong mid-routine.

Within the first, cards move by handling touches directly (Pointer Events)
rather than with the browser's scroll snapping. A hard swipe could fly past
several cards with scroll snapping, and it can't be dragged with a mouse on the
dev page.

## Design

Zak tried a clickable prototype of the hub's side and one of the phone's, and
approved the look of the first ("looking great already"). The measurements below
come from it.

### Items

Fixed, in this order, all equal. Some overlap on purpose ("Get Dressed" and the
individual clothes).

| Name | Picture |
|------|---------|
| Get Up | bed with a smiling sun |
| Use Potty | toilet |
| Get Dressed | T-shirt and jeans |
| Underwear | briefs, recoloured pink |
| Stockings | drawn: pink tights with dots |
| Shirt | T-shirt |
| Dress | dress, recoloured pink |
| Pants | jeans |
| Socks | socks |
| Eat Breakfast | pancakes |
| Brush Teeth | toothbrush |
| Brush Hair | drawn: pink hairbrush |
| Do Hair | ribbon bow |
| Take a Bath | bathtub |
| Put on Pyjamas | drawn: purple with stars |
| Read Bible | closed book with a gold cross |
| Pray | folded hands |
| Give Hug | hugging face |

Pictures come from Microsoft's Fluent Emoji (3D, MIT license), which Zak chose
over ARASAAC's drawings. The three marked "drawn" are ours, in the same style.
Each item is one finished image file, and the license is kept beside them.

Item names and pictures live in one list in the frontend, shared by the hub's
screen and the phone page. The backend stores IDs without knowing what they mean.
An ID that is no longer in the list is ignored.

### Switch

A `routines` feature in the existing list, off by default, owning no card types.
While it is off there is no dock. Turning it off returns the hub's screen from
any routine screen to the clock at once.

### Dock

A rounded bar, centred at the bottom of the clock screen, with a large
"Routines" button (star picture and label). It is light by day and dark when the
clock is dark. The clock's own layout and look are untouched. The dock shows only
with the clock, not over the music controls.

### Choosing

    +--------------------------------------+
    | (<)                                  |
    | +----------------+ +----------------+|
    | | (sunrise)      | | (moon)         ||
    | | Morning        | | Night          ||
    | |                | |                ||
    | | 6 things to do | | 5 things to do ||
    | +----------------+ +----------------+|
    +--------------------------------------+

Two panels fill the screen: Morning in Buddy's yellow with brown text, Night in
its periwinkle with navy text. Each has an outline icon, its name and how many
items it has. A routine with no items is faded and can't be opened. Back returns
to the clock.

### The routine

    +--------------------------------------+
    | (<)     (o)(o)( )( )( )( )           |
    | +----------------------------------+ |
    | |    +--------------------+        | |
    | |__  |                 ( )|   ____ | |
    | |  | |      (picture)     |  |     | |
    | |  | |                    |  |     | |
    | |__| |    Brush Teeth     |  |____ | |
    | |    +--------------------+        | |
    | |          Skip for now            | |
    | +----------------------------------+ |
    +--------------------------------------+

- **Cards:** the current one is large, raised and fully opaque. Its neighbours
  peek in from both sides, smaller, lower and faded.
- **Progress strip:** one small circle per item along the top. The current one is
  ringed. A checked one lights up green with a tick. All 18 must fit.
- **Tap the current card:** its checkmark fills in, the card turns green and stars
  burst out. After about a second it slides to the next unchecked card. Other
  input except back is ignored during that second, so a double tap can't undo it.
- **Tap a checked card:** unchecks it and stays there.
- **Tap a neighbour:** slides to it without checking anything.
- **Skip for now:** slides to the next unchecked card without checking this one.
  It is hidden when this is the only unchecked card left.
- **Next unchecked** means looking forward, then looping round to the start. So
  skipped cards come back, and the end comes only when everything is checked.
- **Swipe:** the cards follow the finger, then settle on one. A swipe moves at
  most one card, however hard, and springs back at either end. It never checks
  anything. A small slip of the finger still counts as a tap. Only the first
  finger counts.
- **Back:** returns to the clock and forgets all progress.
- **Night** uses the periwinkle palette on a navy surround, to be easier on the
  eyes before bed.

### Celebration

When the last item is checked, after its own reward:

- **Morning:** confetti, a smiling sun, "You did it!" and "Have a great day, River".
- **Night:** a calm smiling moon and softly twinkling stars, "All done!" and
  "Sweet dreams, River".
- Both show a row of everything she finished.
- It stays until back is pressed, which returns to the clock. Confetti stops after
  a few seconds, and the night stars keep twinkling.

### With music

- A routine screen stays up when a song starts, stops or is tapped from a card.
  The music plays as usual, and the media controls appear after going back.
- The dock is on the clock, so a routine can't be started while the media controls
  are up. Starting the routine first and tapping a card after works.

### If the connection drops

- A running routine or a celebration carries on regardless.
- The choosing screen stays, but its panels wait until the lists are known again.
- The dock hides until the switches are known again, a few seconds at most.
- A change from the phone never touches a routine that is under way. It applies
  the next time one is started.

### Phone page

- A Routines section between the playback controls and the cards lists Morning
  and Night with their item counts. It shows even while the feature is off, and
  says "Off on the hub", so that routines can be set up beforehand.
- Tapping one opens a sheet. Items that are on are at the top, in order, each
  with a drag handle, picture, name and switch. The rest are under "Not in this
  routine", in the fixed order.
- Switching an item on adds it to the end. Dragging works only by the handle, so
  the page still scrolls normally.
- Every change saves by itself and shows at once. Quick successive changes must
  all survive. A failed save shows a message and the list returns to what the hub
  has.
- Both routines start empty.

### Backend

- Routines are saved in the hub's existing settings file, which is already
  git-ignored and protected in `sync.sh`.
- Connected pages receive both lists on connecting and on every change, like the
  switches. One endpoint replaces a whole routine's list.
- It refuses unknown routines and repeated items. Unusable saved data counts as
  an empty routine. If saving fails, the change applies until a restart and the
  phone says so, as for switches.

### Dev page

- A Features section with the same switches as the phone page's settings,
  including Music. It affects only the Mac's local settings.
- A link to the phone page, for editing routines.
- Mouse clicks and drags stand in for taps and swipes in the preview.

## Calls made while writing this up

- The routine screens use the rounded Nunito font from the prototype, bundled
  with the app. The clock keeps its current font.
- The frontend gets its first unit tests, for the routine's rules (checking,
  skipping, looping, finishing), because they are easy to get subtly wrong.
- Two phones editing the same routine: the last change wins.
- River's name is written in the celebration text, not configurable.

## Success

- With the switch off, the hub looks and behaves exactly as it did before.
- Zak can set up a routine on the phone, turn the switch on, and River can go
  from the clock to the celebration using only taps.
- Skipping everything once and then checking everything reaches the celebration.
- Leaving at any point and starting again gives a fresh routine.

## Left to the builder

Module layout, endpoint and message names, animation details and timings, exact
colours and sizes, how images are produced, and how dragging is implemented.

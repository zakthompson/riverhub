// Small fingers slip, so a tap may move a fair bit
const MAX_TAP_PX = 24
const MIN_SWIPE_PX = 60

export type Gesture = 'tap' | 'next' | 'previous' | 'none'

/**
 * What a finger meant that was lifted `distance` to the right (or left) of where it landed.
 * `furthest` is how far away it got in any direction, as rubbing the screen isn't tapping it.
 */
export const readGesture = (distance: number, furthest: number): Gesture => {
  if (furthest <= MAX_TAP_PX) return 'tap'
  if (Math.abs(distance) < MIN_SWIPE_PX) return 'none'
  return distance < 0 ? 'next' : 'previous'
}

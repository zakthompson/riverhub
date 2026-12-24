// Small fingers slip, so a tap may move a fair bit
const MAX_TAP_PX = 24
const MIN_SWIPE_PX = 60

export type Gesture = 'tap' | 'next' | 'previous' | 'none'

/** What a finger meant that was lifted this far right (or left) of where it landed */
export const readGesture = (distance: number): Gesture => {
  if (Math.abs(distance) <= MAX_TAP_PX) return 'tap'
  if (Math.abs(distance) < MIN_SWIPE_PX) return 'none'
  return distance < 0 ? 'next' : 'previous'
}

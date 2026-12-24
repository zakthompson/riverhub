import { expect, test } from 'vitest'
import {
  canSkip,
  goTo,
  goToNextUnchecked,
  isFinished,
  startProgress,
  toggleCurrent,
  type Progress,
} from './progress'

const check = (progress: Progress) => goToNextUnchecked(toggleCurrent(progress))
const times = (count: number, step: (progress: Progress) => Progress, from: Progress) =>
  Array.from({ length: count }).reduce<Progress>(step, from)

test('starts on the first card with nothing checked', () => {
  expect(startProgress(3)).toEqual({ checked: [false, false, false], current: 0 })
})

test('checking a card and moving on shows the next one', () => {
  expect(check(startProgress(3))).toEqual({ checked: [true, false, false], current: 1 })
})

test('tapping a checked card unchecks it and stays there', () => {
  const checked = toggleCurrent(goTo(startProgress(3), 1))
  expect(toggleCurrent(checked)).toEqual({ checked: [false, false, false], current: 1 })
})

test('skipping leaves the card unchecked', () => {
  expect(goToNextUnchecked(startProgress(3))).toEqual({
    checked: [false, false, false],
    current: 1,
  })
})

test('moving on passes over cards that are already checked', () => {
  const secondChecked = toggleCurrent(goTo(startProgress(3), 1))
  expect(goToNextUnchecked(goTo(secondChecked, 0)).current).toBe(2)
})

test('moving on from the last card loops round to a skipped one', () => {
  const firstChecked = check(startProgress(3))
  expect(goToNextUnchecked(goTo(firstChecked, 2)).current).toBe(1)
})

test('moving on stays put when no other card is unchecked', () => {
  const lastLeft = times(2, check, startProgress(3))
  expect(goToNextUnchecked(lastLeft)).toEqual(lastLeft)
})

test('skipping everything once and then checking everything finishes', () => {
  const skipped = times(3, goToNextUnchecked, startProgress(3))
  expect(skipped.current).toBe(0)
  expect(isFinished(times(2, check, skipped))).toBe(false)
  expect(isFinished(times(3, check, skipped))).toBe(true)
})

test('a routine with one item finishes when it is checked', () => {
  expect(isFinished(toggleCurrent(startProgress(1)))).toBe(true)
})

test('there is nothing to skip to from the only unchecked card', () => {
  expect(canSkip(startProgress(3))).toBe(true)
  const lastLeft = times(2, check, startProgress(3))
  expect(canSkip(lastLeft)).toBe(false)
  // From a checked card, the last unchecked one can still be reached
  expect(canSkip(goTo(lastLeft, 0))).toBe(true)
})

test('going past either end changes nothing', () => {
  const start = startProgress(3)
  expect(goTo(start, -1)).toEqual(start)
  expect(goTo(goTo(start, 2), 3).current).toBe(2)
})

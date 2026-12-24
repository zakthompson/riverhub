import { expect, test } from 'vitest'
import { readGesture } from './gestures'

test.each([0, 24, -24])('a finger that moved %ipx tapped', (distance) => {
  expect(readGesture(distance)).toBe('tap')
})

test.each([25, -59])('a finger that moved %ipx did nothing', (distance) => {
  expect(readGesture(distance)).toBe('none')
})

test('swiping left moves forward by one, however hard', () => {
  expect(readGesture(-60)).toBe('next')
  expect(readGesture(-1200)).toBe('next')
})

test('swiping right moves back by one', () => {
  expect(readGesture(60)).toBe('previous')
})

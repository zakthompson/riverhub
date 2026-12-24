import { expect, test } from 'vitest'
import { moveItem } from './moveItem'

const IDS = ['a', 'b', 'c', 'd']

test.each([
  { from: 0, to: 2, expected: ['b', 'c', 'a', 'd'] },
  { from: 3, to: 0, expected: ['d', 'a', 'b', 'c'] },
  { from: 1, to: 3, expected: ['a', 'c', 'd', 'b'] },
  { from: 2, to: 2, expected: IDS },
])('moving $from to $to gives $expected', ({ from, to, expected }) => {
  expect(moveItem(IDS, from, to)).toEqual(expected)
})

import { expect, test } from 'vitest'
import { findItems, ITEMS } from './items'

test('has all the items, each with its own ID and name', () => {
  expect(ITEMS).toHaveLength(18)
  expect(new Set(ITEMS.map((item) => item.id)).size).toBe(18)
  expect(new Set(ITEMS.map((item) => item.name)).size).toBe(18)
})

test('finds items in the order of the routine', () => {
  expect(findItems(['pray', 'bath']).map((item) => item.name)).toEqual(['Pray', 'Take a Bath'])
})

test('leaves out items that no longer exist', () => {
  expect(findItems(['removed', 'bath', 'gone']).map((item) => item.id)).toEqual(['bath'])
})

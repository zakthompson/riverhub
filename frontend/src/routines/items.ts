import bath from './images/bath.png'
import bible from './images/bible.png'
import breakfast from './images/breakfast.png'
import brushHair from './images/brush-hair.png'
import brushTeeth from './images/brush-teeth.png'
import doHair from './images/do-hair.png'
import dress from './images/dress.png'
import getDressed from './images/get-dressed.png'
import getUp from './images/get-up.png'
import hug from './images/hug.png'
import pants from './images/pants.png'
import potty from './images/potty.png'
import pray from './images/pray.png'
import pyjamas from './images/pyjamas.png'
import shirt from './images/shirt.png'
import socks from './images/socks.png'
import stockings from './images/stockings.png'
import underwear from './images/underwear.png'

export type RoutineId = 'morning' | 'night'

/** The IDs of each routine's items, in order */
export type Routines = Record<RoutineId, string[]>

export const ROUTINE_NAMES: Record<RoutineId, string> = { morning: 'Morning', night: 'Night' }

export interface RoutineItem {
  id: string
  name: string
  image: string
}

/** Everything a routine can have. The hub saves the IDs, so changing one removes the item. */
export const ITEMS: RoutineItem[] = [
  { id: 'get-up', name: 'Get Up', image: getUp },
  { id: 'potty', name: 'Use Potty', image: potty },
  { id: 'get-dressed', name: 'Get Dressed', image: getDressed },
  { id: 'underwear', name: 'Underwear', image: underwear },
  { id: 'stockings', name: 'Stockings', image: stockings },
  { id: 'shirt', name: 'Shirt', image: shirt },
  { id: 'dress', name: 'Dress', image: dress },
  { id: 'pants', name: 'Pants', image: pants },
  { id: 'socks', name: 'Socks', image: socks },
  { id: 'breakfast', name: 'Eat Breakfast', image: breakfast },
  { id: 'brush-teeth', name: 'Brush Teeth', image: brushTeeth },
  { id: 'brush-hair', name: 'Brush Hair', image: brushHair },
  { id: 'do-hair', name: 'Do Hair', image: doHair },
  { id: 'bath', name: 'Take a Bath', image: bath },
  { id: 'pyjamas', name: 'Put on Pyjamas', image: pyjamas },
  { id: 'bible', name: 'Read Bible', image: bible },
  { id: 'pray', name: 'Pray', image: pray },
  { id: 'hug', name: 'Give Hug', image: hug },
]

/** A saved routine may still have an item that was since removed, so those are left out. */
export const findItems = (ids: string[]) =>
  ids.flatMap((id) => ITEMS.find((item) => item.id === id) ?? [])

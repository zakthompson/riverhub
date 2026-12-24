import { isFeatureOn, ROUTINES } from '../hooks/useHubState'
import moon from '../routines/images/moon.png'
import sun from '../routines/images/sun.png'
import { findItems, ROUTINE_NAMES, type RoutineId, type Routines } from '../routines/items'
import type { Feature } from '../types/websocket'

const ROWS: { id: RoutineId; picture: string; color: string }[] = [
  { id: 'morning', picture: sun, color: 'bg-[#fde08d]' },
  { id: 'night', picture: moon, color: 'bg-[#8fa3e8]' },
]

interface RoutineListProps {
  routines: Routines
  features: Feature[] | null
  onEdit: (id: RoutineId) => void
}

export function RoutineList({ routines, features, onEdit }: RoutineListProps) {
  return (
    <section className="flex flex-col gap-3">
      <div className="flex items-center justify-between">
        <h2 className="text-lg font-semibold">Routines</h2>
        {features && !isFeatureOn(features, ROUTINES) && (
          <p className="text-sm text-slate-400">Off on the hub</p>
        )}
      </div>
      <ul className="flex flex-col gap-2">
        {ROWS.map(({ id, picture, color }) => {
          const count = findItems(routines[id]).length

          return (
            <li key={id}>
              <button
                className="flex w-full items-center gap-3 rounded-2xl bg-slate-900 p-3 text-left"
                onClick={() => onEdit(id)}
              >
                <span
                  className={`flex h-11 w-11 flex-none items-center justify-center rounded-xl ${color}`}
                >
                  <img src={picture} alt="" className="h-8 w-8" />
                </span>
                <span className="flex-1">
                  <span className="block font-medium">{ROUTINE_NAMES[id]}</span>
                  <span className="block text-sm text-slate-400">
                    {count} {count === 1 ? 'item' : 'items'}
                  </span>
                </span>
                <span aria-hidden="true" className="text-xl text-slate-400">
                  ›
                </span>
              </button>
            </li>
          )
        })}
      </ul>
    </section>
  )
}

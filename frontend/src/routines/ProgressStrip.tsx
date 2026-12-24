import type { RoutineItem } from './items'
import type { Progress } from './progress'
import { Tick } from './Tick'

// More than this only fit across the screen when smaller
const MAX_LARGE_DOTS = 12

export function ProgressStrip({ items, progress }: { items: RoutineItem[]; progress: Progress }) {
  const size = items.length > MAX_LARGE_DOTS ? 'h-11.5 w-11.5' : 'h-15 w-15'

  return (
    <ol className="flex gap-1.5 rounded-full bg-(--strip) p-2">
      {items.map(({ id, name, image }, index) => {
        const isChecked = progress.checked[index]
        const isCurrent = index === progress.current

        return (
          <li
            key={id}
            aria-current={isCurrent ? 'step' : undefined}
            className={`relative flex items-center justify-center rounded-full transition-colors duration-300 ${size} ${isChecked ? 'bg-[#c9efb4]' : 'bg-white/60'} ${isCurrent ? 'outline-4 outline-(--ring)' : ''}`}
          >
            <img
              src={image}
              alt={isChecked ? `${name}, done` : name}
              className={`h-2/3 w-2/3 transition-opacity duration-300 ${isChecked ? '' : 'opacity-55'}`}
            />
            <span
              className={`absolute -right-0.5 -bottom-0.5 flex h-6 w-6 items-center justify-center rounded-full bg-[#57b847] text-white transition-transform duration-300 ${isChecked ? '' : 'scale-0'}`}
            >
              <Tick className="h-4 w-4" />
            </span>
          </li>
        )
      })}
    </ol>
  )
}

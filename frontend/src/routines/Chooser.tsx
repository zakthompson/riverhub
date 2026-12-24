import { findItems, ROUTINE_NAMES, type RoutineId, type Routines } from './items'
import { Screen } from './Screen'
import { TouchButton } from './TouchButton'

const PANELS: { id: RoutineId; colors: string; icon: string }[] = [
  {
    id: 'morning',
    colors: 'bg-[#fde08d] text-[#7a6330]',
    icon: 'M2 18h20M6 18a6 6 0 0112 0M12 5v3M4.2 10.2l1.8 1.8M19.8 10.2L18 12M1.8 14.5l1.7.6M22.2 14.5l-1.7.6M6 21.5h12',
  },
  {
    id: 'night',
    colors: 'bg-[#8fa3e8] text-[#2b3870]',
    icon: 'M20.5 14.2A8.8 8.8 0 119.8 3.5a7 7 0 0010.7 10.7z',
  },
]

interface ChooserProps {
  /** null while the hub can't be reached */
  routines: Routines | null
  onChoose: (id: RoutineId) => void
  onBack: () => void
}

export function Chooser({ routines, onChoose, onBack }: ChooserProps) {
  return (
    <Screen palette="morning" onBack={onBack}>
      <div className="flex min-h-0 flex-1 gap-6">
        {PANELS.map(({ id, colors, icon }) => {
          const count = routines ? findItems(routines[id]).length : 0

          return (
            <TouchButton
              key={id}
              onPress={() => onChoose(id)}
              disabled={count === 0}
              className={`flex flex-1 flex-col items-start rounded-[44px] p-12 disabled:opacity-40 ${colors}`}
            >
              <svg
                className="h-50 w-50"
                fill="none"
                stroke="currentColor"
                viewBox="0 0 24 24"
                aria-hidden="true"
              >
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d={icon} />
              </svg>
              <span className="mt-5 text-[80px] leading-tight font-extrabold">
                {ROUTINE_NAMES[id]}
              </span>
              {routines && (
                <span className="mt-auto rounded-[22px] bg-white/40 px-7 py-3 text-[32px] leading-tight font-extrabold">
                  {count} {count === 1 ? 'thing' : 'things'} to do
                </span>
              )}
            </TouchButton>
          )
        })}
      </div>
    </Screen>
  )
}

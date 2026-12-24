import { isDaytime, useNow } from '../hooks/useNow'
import routines from './images/routines.png'
import { TouchButton } from './TouchButton'
import './routines.css'

/** Sits under the clock, and goes dark when it does. */
export function Dock({ onOpenRoutines }: { onOpenRoutines: () => void }) {
  const isDay = isDaytime(useNow())

  return (
    <nav
      className={`routines fixed bottom-6 left-1/2 flex -translate-x-1/2 gap-4 rounded-[34px] p-3 ${isDay ? 'bg-gray-100' : 'bg-gray-700'}`}
      onContextMenu={(event) => event.preventDefault()}
    >
      <TouchButton
        onPress={onOpenRoutines}
        className={`flex items-center gap-3.5 rounded-3xl py-3 pr-7 pl-4 text-[28px] font-extrabold shadow-md ${isDay ? 'bg-white text-stone-700' : 'bg-gray-600 text-gray-100'}`}
      >
        <img src={routines} alt="" className="h-13 w-13" />
        Routines
      </TouchButton>
    </nav>
  )
}

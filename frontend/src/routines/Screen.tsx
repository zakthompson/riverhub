import type { ReactNode } from 'react'
import type { RoutineId } from './items'
import { TouchButton } from './TouchButton'
import './routines.css'

interface ScreenProps {
  palette: RoutineId
  onBack: () => void
  header?: ReactNode
  children: ReactNode
}

/** What every routine screen has in common: its colours, and the way back to the clock. */
export function Screen({ palette, onBack, header, children }: ScreenProps) {
  return (
    <main
      data-palette={palette}
      className="routines flex h-screen flex-col gap-5 overflow-hidden bg-(--surround) p-6 pt-5"
      onContextMenu={(event) => event.preventDefault()}
    >
      <header className="flex h-19 flex-none items-center gap-6">
        <TouchButton
          onPress={onBack}
          label="Back to the clock"
          className="flex h-19 w-19 flex-none items-center justify-center rounded-full bg-(--back) text-(--back-ink)"
        >
          <svg
            className="h-10 w-10"
            fill="none"
            stroke="currentColor"
            viewBox="0 0 24 24"
            aria-hidden="true"
          >
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={4} d="M15 4l-8 8 8 8" />
          </svg>
        </TouchButton>
        {/* As wide on the right as the button is on the left, to centre what's between */}
        <div className="flex flex-1 justify-center pr-25">{header}</div>
      </header>
      {children}
    </main>
  )
}

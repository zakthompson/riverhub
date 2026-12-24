import { useState } from 'react'
import { Chooser } from './Chooser'
import { findItems, type RoutineId, type RoutineItem, type Routines } from './items'
import { Runner } from './Runner'

interface RoutinesScreenProps {
  routines: Routines | null
  onExit: () => void
}

export function RoutinesScreen({ routines, onExit }: RoutinesScreenProps) {
  // The items are copied on starting, so changes from the phone wait until the next time
  const [started, setStarted] = useState<{ id: RoutineId; items: RoutineItem[] } | null>(null)

  if (started) return <Runner routineId={started.id} items={started.items} onExit={onExit} />

  return (
    <Chooser
      routines={routines}
      onChoose={(id) => routines && setStarted({ id, items: findItems(routines[id]) })}
      onBack={onExit}
    />
  )
}

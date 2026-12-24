import { useEffect, useRef, useState } from 'react'
import { Celebration } from './Celebration'
import type { RoutineId, RoutineItem } from './items'
import {
  canSkip,
  goTo,
  goToNextUnchecked,
  isFinished,
  startProgress,
  toggleCurrent,
} from './progress'
import { ProgressStrip } from './ProgressStrip'
import { Screen } from './Screen'
import { StarBurst } from './StarBurst'
import { Tick } from './Tick'
import { TouchButton } from './TouchButton'
import { isSliding, useCardGestures } from './useCardGestures'

// How long a checked card stays, for River to enjoy it
const REWARD_MS = 1000

const CARD_SPACING_PX = 640
const NEIGHBOUR_DROP_PX = 26
const NEIGHBOUR_SHRINK = 0.12

/** Position 0 is the raised card in the middle, and 1 the next one to its right. */
const cardTransform = (position: number) => {
  const lowered = Math.min(Math.abs(position), 1)
  return `translate(${position * CARD_SPACING_PX}px, ${lowered * NEIGHBOUR_DROP_PX}px) scale(${1 - lowered * NEIGHBOUR_SHRINK})`
}

/** However far the finger goes, the cards move by at most one */
const limitToOneCard = (offset: number) => Math.max(-1, Math.min(1, offset / CARD_SPACING_PX))

interface RunnerProps {
  routineId: RoutineId
  items: RoutineItem[]
  onExit: () => void
}

export function Runner({ routineId, items, onExit }: RunnerProps) {
  const [progress, setProgress] = useState(() => startProgress(items.length))
  const [isRewarding, setIsRewarding] = useState(false)
  const cardsRef = useRef<HTMLUListElement>(null)

  useEffect(() => {
    if (!isRewarding) return
    const timer = setTimeout(() => {
      setIsRewarding(false)
      setProgress(goToNextUnchecked)
    }, REWARD_MS)
    return () => clearTimeout(timer)
  }, [isRewarding])

  const tap = (index: number) => {
    if (index !== progress.current) {
      setProgress(goTo(progress, index))
      return
    }
    setProgress(toggleCurrent(progress))
    setIsRewarding(!progress.checked[index])
  }

  const skip = () => {
    // Tapping twice would pass over a card that has barely come into view
    if (cardsRef.current && isSliding(cardsRef.current)) return
    setProgress(goToNextUnchecked(progress))
  }

  const { dragOffset, handlers } = useCardGestures({
    isPaused: isRewarding,
    onTap: tap,
    onSwipe: (step) => setProgress(goTo(progress, progress.current + step)),
  })
  const dragged = limitToOneCard(dragOffset ?? 0)

  if (isFinished(progress) && !isRewarding) {
    return <Celebration routineId={routineId} items={items} onExit={onExit} />
  }

  return (
    <Screen
      palette={routineId}
      onBack={onExit}
      header={<ProgressStrip items={items} progress={progress} />}
    >
      <div className="relative min-h-0 flex-1 overflow-hidden rounded-[44px] bg-(--panel)">
        <ul ref={cardsRef} className="absolute inset-0 cursor-grab" {...handlers}>
          {items.map(({ id, name, image }, index) => {
            const isCurrent = index === progress.current
            const isChecked = progress.checked[index]

            return (
              <li
                key={id}
                data-index={index}
                className={`absolute top-6 left-1/2 -ml-75 h-109 w-150 rounded-[40px] p-4.5 ${isChecked ? 'bg-[#d5f2c2]' : 'bg-(--card)'} ${isCurrent ? 'shadow-xl' : 'opacity-60'} ${dragOffset === null ? 'transition-[transform,opacity] duration-350 ease-out' : ''}`}
                style={{ transform: cardTransform(index - progress.current + dragged) }}
              >
                <div className="relative flex h-74 items-center justify-center rounded-[28px] bg-(--picture)">
                  <img src={image} alt="" className="h-64 w-64" />
                  {isCurrent && isRewarding && <StarBurst />}
                </div>
                <p className="mt-4 text-center text-[54px] leading-tight font-extrabold whitespace-nowrap text-(--ink)">
                  {name}
                </p>
                <span
                  className={`absolute top-9.5 right-9.5 flex h-19 w-19 items-center justify-center rounded-full border-6 text-white ${isChecked ? 'border-[#57b847] bg-[#57b847]' : 'border-(--tick-border) bg-white'}`}
                >
                  {isChecked && (
                    <Tick className="h-11 w-11 animate-[routines-pop_400ms_cubic-bezier(0.3,1.9,0.5,1)]" />
                  )}
                </span>
              </li>
            )
          })}
        </ul>
        {canSkip(progress) && (
          <TouchButton
            onPress={skip}
            disabled={isRewarding}
            className="absolute bottom-5 left-1/2 -translate-x-1/2 rounded-full bg-white/35 px-11 py-3 text-[30px] leading-tight font-extrabold text-(--ink)"
          >
            Skip for now
          </TouchButton>
        )}
      </div>
    </Screen>
  )
}

import { useState, type CSSProperties } from 'react'
import moon from './images/moon.png'
import star from './images/star.png'
import sun from './images/sun.png'
import type { RoutineId, RoutineItem } from './items'
import { Screen } from './Screen'

const CONTENT = {
  morning: { picture: sun, title: 'You did it!', message: 'Have a great day, River' },
  night: { picture: moon, title: 'All done!', message: 'Sweet dreams, River' },
}

const CONFETTI_COUNT = 140
const CONFETTI_STARTS_WITHIN_MS = 4000
const CONFETTI_COLORS = ['#ef4444', '#3b82f6', '#57b847', '#f472b6', '#a78bfa', '#fb923c']
const TWINKLE_COUNT = 14
const TWINKLE_MS = 4000

const randomBetween = (min: number, max: number) => min + Math.random() * (max - min)

const createConfetti = (): CSSProperties[] =>
  Array.from({ length: CONFETTI_COUNT }, (_, index) => {
    const size = randomBetween(12, 26)
    return {
      left: `${randomBetween(0, 100)}%`,
      width: size,
      height: size,
      backgroundColor: CONFETTI_COLORS[index % CONFETTI_COLORS.length],
      borderRadius: index % 3 === 0 ? '50%' : 4,
      animationDuration: `${randomBetween(2200, 4000)}ms`,
      animationDelay: `${randomBetween(0, CONFETTI_STARTS_WITHIN_MS)}ms`,
      '--drift': `${randomBetween(-100, 100)}px`,
      '--spin': `${randomBetween(180, 900)}deg`,
    }
  })

const createTwinkles = (): CSSProperties[] =>
  Array.from({ length: TWINKLE_COUNT }, (_, index) => {
    const size = randomBetween(22, 52)
    return {
      // Spread evenly, or they would bunch up
      left: `${((index + Math.random()) / TWINKLE_COUNT) * 95}%`,
      top: `${randomBetween(4, 88)}%`,
      width: size,
      height: size,
      animationDelay: `${randomBetween(0, TWINKLE_MS)}ms`,
    }
  })

function Confetti() {
  const [pieces] = useState(createConfetti)
  return pieces.map((style, index) => (
    <span
      key={index}
      className="pointer-events-none fixed -top-8 animate-[routines-fall_ease-in_both]"
      style={style}
    />
  ))
}

function Twinkles() {
  const [stars] = useState(createTwinkles)
  return stars.map((style, index) => (
    <img
      key={index}
      src={star}
      alt=""
      className="absolute animate-[routines-twinkle_4s_ease-in-out_infinite_both]"
      style={style}
    />
  ))
}

interface CelebrationProps {
  routineId: RoutineId
  items: RoutineItem[]
  onExit: () => void
}

export function Celebration({ routineId, items, onExit }: CelebrationProps) {
  const { picture, title, message } = CONTENT[routineId]

  return (
    <Screen palette={routineId} onBack={onExit}>
      <div className="relative flex min-h-0 flex-1 flex-col items-center justify-center overflow-hidden rounded-[44px] bg-(--panel) text-(--ink)">
        {routineId === 'night' && <Twinkles />}
        <div className="animate-[routines-pop_900ms_cubic-bezier(0.3,1.7,0.5,1)]">
          <img
            src={picture}
            alt=""
            className="h-55 w-55 animate-[routines-bob_3s_ease-in-out_infinite]"
          />
        </div>
        <h1 className="animate-[routines-pop_700ms_cubic-bezier(0.3,1.7,0.5,1)] text-[104px] leading-tight font-black">
          {title}
        </h1>
        <p className="text-[42px] font-bold opacity-85">{message}</p>
        <ul className="mt-5 flex gap-2.5">
          {items.map(({ id, name, image }) => (
            <li key={id}>
              <img src={image} alt={name} className="h-11.5 w-11.5" />
            </li>
          ))}
        </ul>
      </div>
      {routineId === 'morning' && <Confetti />}
    </Screen>
  )
}

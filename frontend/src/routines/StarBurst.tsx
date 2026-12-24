import type { CSSProperties } from 'react'
import star from './images/star.png'

const STAR_COUNT = 10
const DISTANCES_PX = [140, 190, 165]

const STARS = Array.from({ length: STAR_COUNT }, (_, index) => {
  const angle = (index / STAR_COUNT) * 2 * Math.PI
  const distance = DISTANCES_PX[index % DISTANCES_PX.length]
  return {
    '--x': `${Math.cos(angle) * distance}px`,
    '--y': `${Math.sin(angle) * distance}px`,
  } as CSSProperties
})

/** Stars flying out of the middle of whatever this is placed in */
export function StarBurst() {
  return (
    <div className="pointer-events-none absolute inset-0 z-10 flex items-center justify-center">
      {STARS.map((position, index) => (
        <img
          key={index}
          src={star}
          alt=""
          className="absolute h-11 w-11 animate-[routines-burst_900ms_ease-out_both]"
          style={position}
        />
      ))}
    </div>
  )
}

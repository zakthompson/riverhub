import { useRef, useState, type PointerEvent } from 'react'
import { readGesture } from './gestures'

interface Touch {
  pointerId: number
  startX: number
  startY: number
  furthest: number
  cardIndex?: string
}

interface CardGestures {
  isPaused: boolean
  onTap: (index: number) => void
  onSwipe: (step: 1 | -1) => void
}

export const isSliding = (cards: Element) =>
  cards
    .getAnimations({ subtree: true })
    .some(
      (animation) =>
        animation instanceof CSSTransition && animation.transitionProperty === 'transform'
    )

/**
 * Follows the first finger to land on the cards, and reports what it meant once lifted.
 * Each card needs a data-index. A tap while they slide is ignored, because it would land on
 * a card that is only passing by.
 */
export function useCardGestures({ isPaused, onTap, onSwipe }: CardGestures) {
  const touch = useRef<Touch | null>(null)
  const [dragOffset, setDragOffset] = useState<number | null>(null)

  const release = () => {
    touch.current = null
    setDragOffset(null)
  }

  const handlers = {
    onPointerDown: (event: PointerEvent<HTMLElement>) => {
      if (isPaused || touch.current || event.button !== 0) return
      const card = (event.target as Element).closest<HTMLElement>('[data-index]')
      touch.current = {
        pointerId: event.pointerId,
        startX: event.clientX,
        startY: event.clientY,
        furthest: 0,
        cardIndex: isSliding(event.currentTarget) ? undefined : card?.dataset.index,
      }
      event.currentTarget.setPointerCapture(event.pointerId)
    },
    onPointerMove: (event: PointerEvent) => {
      if (event.pointerId !== touch.current?.pointerId) return
      const { startX, startY, furthest } = touch.current
      const distance = Math.hypot(event.clientX - startX, event.clientY - startY)
      touch.current.furthest = Math.max(furthest, distance)
      setDragOffset(event.clientX - startX)
    },
    onPointerUp: (event: PointerEvent) => {
      if (event.pointerId !== touch.current?.pointerId) return
      const { startX, furthest, cardIndex } = touch.current
      release()

      const gesture = readGesture(event.clientX - startX, furthest)
      if (gesture === 'tap' && cardIndex !== undefined) onTap(Number(cardIndex))
      if (gesture === 'next') onSwipe(1)
      if (gesture === 'previous') onSwipe(-1)
    },
    // Also follows a normal release, when there is nothing left to do
    onLostPointerCapture: (event: PointerEvent) => {
      if (event.pointerId === touch.current?.pointerId) release()
    },
  }

  return { dragOffset, handlers }
}

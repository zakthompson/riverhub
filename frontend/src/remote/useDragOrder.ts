import { useEffect, useRef, useState, type CSSProperties, type PointerEvent } from 'react'
import { moveItem } from './moveItem'

// A finger that is only resting on a handle shouldn't scroll the list
const MIN_DRAG_PX = 8
// Holding a row this close to the top or bottom of the screen scrolls the list
const SCROLL_ZONE_PX = 90
const MAX_SCROLL_PX_PER_FRAME = 10

const scrollSpeed = (y: number) => {
  const fromBottom = window.innerHeight - y
  const depth = y < SCROLL_ZONE_PX ? y - SCROLL_ZONE_PX : Math.max(0, SCROLL_ZONE_PX - fromBottom)
  return (depth / SCROLL_ZONE_PX) * MAX_SCROLL_PX_PER_FRAME
}

interface Drag {
  pointerId: number
  index: number
  rowHeight: number
  scroller: Element
  startY: number
  startScroll: number
  y: number
  hasMoved: boolean
}

/**
 * Reorders a list by dragging rows of equal height by their handles. Must be inside a
 * dialog, which it scrolls when needed.
 */
export function useDragOrder(ids: string[], onReorder: (ids: string[]) => void) {
  const drag = useRef<Drag | null>(null)
  const [dragged, setDragged] = useState<{ index: number; to: number; offset: number } | null>(null)
  const isDragging = dragged !== null

  useEffect(() => {
    if (!isDragging) return
    let frame = requestAnimationFrame(function follow() {
      if (!drag.current) return
      const { index, rowHeight, scroller, startY, startScroll, y, hasMoved } = drag.current
      if (hasMoved) scroller.scrollTop += scrollSpeed(y)
      const wanted = y - startY + scroller.scrollTop - startScroll
      const offset = Math.max(
        -index * rowHeight,
        Math.min((ids.length - 1 - index) * rowHeight, wanted)
      )
      setDragged({ index, to: index + Math.round(offset / rowHeight), offset })
      frame = requestAnimationFrame(follow)
    })
    return () => cancelAnimationFrame(frame)
  }, [isDragging, ids.length])

  const release = () => {
    drag.current = null
    setDragged(null)
  }

  const handleProps = (index: number) => ({
    onPointerDown: (event: PointerEvent<HTMLElement>) => {
      const row = event.currentTarget.closest('li')
      const scroller = event.currentTarget.closest('dialog')
      if (drag.current || !row || !scroller) return
      const next = row.nextElementSibling ?? row.previousElementSibling
      if (!next) return
      drag.current = {
        pointerId: event.pointerId,
        index,
        // Includes the gap between rows
        rowHeight: Math.abs(next.getBoundingClientRect().top - row.getBoundingClientRect().top),
        scroller,
        startY: event.clientY,
        startScroll: scroller.scrollTop,
        y: event.clientY,
        hasMoved: false,
      }
      event.currentTarget.setPointerCapture(event.pointerId)
      setDragged({ index, to: index, offset: 0 })
    },
    onPointerMove: (event: PointerEvent) => {
      if (event.pointerId !== drag.current?.pointerId) return
      drag.current.y = event.clientY
      drag.current.hasMoved ||= Math.abs(event.clientY - drag.current.startY) >= MIN_DRAG_PX
    },
    onPointerUp: (event: PointerEvent) => {
      if (event.pointerId !== drag.current?.pointerId) return
      release()
      if (dragged && dragged.to !== index) onReorder(moveItem(ids, index, dragged.to))
    },
    onLostPointerCapture: (event: PointerEvent) => {
      if (event.pointerId === drag.current?.pointerId) release()
    },
  })

  /** Where a row is drawn while one is being dragged past the others */
  const rowStyle = (index: number): CSSProperties => {
    if (!dragged) return {}
    if (index === dragged.index) {
      return { transform: `translateY(${dragged.offset}px)`, position: 'relative', zIndex: 1 }
    }
    const isPassed =
      dragged.index < index ? index <= dragged.to : index >= dragged.to && index < dragged.index
    const step = isPassed ? Math.sign(dragged.index - index) * 100 : 0
    return { transform: `translateY(calc(${step}% + ${Math.sign(step)} * var(--row-gap)))` }
  }

  return { draggedIndex: dragged?.index ?? null, handleProps, rowStyle }
}

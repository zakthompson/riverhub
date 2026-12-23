import { useEffect, useRef, useState } from 'react'

// The hub's touchscreen
const SCREEN_WIDTH = 1280
const SCREEN_HEIGHT = 720

/** The real app at the hub's resolution, shrunk to fit so its layout never changes. */
export function AppPreview() {
  const containerRef = useRef<HTMLDivElement>(null)
  const [scale, setScale] = useState(0)

  useEffect(() => {
    const container = containerRef.current
    if (!container) return

    const observer = new ResizeObserver(([{ contentRect }]) =>
      setScale(Math.min(contentRect.width / SCREEN_WIDTH, contentRect.height / SCREEN_HEIGHT, 1))
    )
    observer.observe(container)
    return () => observer.disconnect()
  }, [])

  return (
    <div ref={containerRef} className="flex min-h-0 flex-1 items-center justify-center">
      <div
        className="overflow-hidden rounded-lg shadow-2xl"
        style={{ width: SCREEN_WIDTH * scale, height: SCREEN_HEIGHT * scale }}
      >
        <iframe
          src="/"
          title="RiverHub"
          width={SCREEN_WIDTH}
          height={SCREEN_HEIGHT}
          className="max-w-none origin-top-left border-0"
          style={{ transform: `scale(${scale})` }}
        />
      </div>
    </div>
  )
}

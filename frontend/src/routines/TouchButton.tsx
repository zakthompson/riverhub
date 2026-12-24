import { useRef, type ReactNode, type TouchEvent } from 'react'

interface TouchButtonProps {
  onPress: () => void
  className: string
  children: ReactNode
  disabled?: boolean
  label?: string
}

/**
 * A button for small fingers. The browser drops a click if the finger slides a couple of
 * millimetres, so this accepts any touch that is lifted while still on the button.
 */
export function TouchButton({ onPress, className, children, disabled, label }: TouchButtonProps) {
  // A finger may already be resting here when the button starts working
  const startedEnabled = useRef(false)

  const handleTouchEnd = (event: TouchEvent<HTMLButtonElement>) => {
    // The click that would follow could land on whatever this button brings up
    event.preventDefault()
    if (disabled || !startedEnabled.current || event.targetTouches.length > 0) return
    const { clientX, clientY } = event.changedTouches[0]
    if (event.currentTarget.contains(document.elementFromPoint(clientX, clientY))) onPress()
  }

  return (
    <button
      className={`transition-transform active:scale-95 ${className}`}
      onTouchStart={() => {
        startedEnabled.current = !disabled
      }}
      onTouchEnd={handleTouchEnd}
      onClick={onPress}
      disabled={disabled}
      aria-label={label}
    >
      {children}
    </button>
  )
}

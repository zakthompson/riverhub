import type { ReactNode, TouchEvent } from 'react'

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
  const handleTouchEnd = (event: TouchEvent<HTMLButtonElement>) => {
    // The click that would follow could land on whatever this button brings up
    event.preventDefault()
    if (disabled || event.targetTouches.length > 0) return
    const { clientX, clientY } = event.changedTouches[0]
    if (event.currentTarget.contains(document.elementFromPoint(clientX, clientY))) onPress()
  }

  return (
    <button
      className={`transition-transform active:scale-95 ${className}`}
      onTouchEnd={handleTouchEnd}
      onClick={onPress}
      disabled={disabled}
      aria-label={label}
    >
      {children}
    </button>
  )
}

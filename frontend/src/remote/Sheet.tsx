import { useEffect, useRef, type ReactNode } from 'react'
import { Icon } from '../components/Icon'

interface SheetProps {
  title: string
  onClose: () => void
  children: ReactNode
}

/** Covers the page. As a native dialog, it also closes with Android's back gesture. */
export function Sheet({ title, onClose, children }: SheetProps) {
  const dialogRef = useRef<HTMLDialogElement>(null)

  useEffect(() => {
    const dialog = dialogRef.current
    if (dialog && !dialog.open) dialog.showModal()
  }, [])

  return (
    <dialog
      ref={dialogRef}
      onClose={onClose}
      aria-label={title}
      className="m-0 h-dvh max-h-none w-full max-w-none overflow-y-auto bg-slate-950 text-slate-100"
    >
      <div className="mx-auto flex max-w-lg flex-col gap-6 p-4">
        <header className="flex items-center justify-between">
          <h2 className="text-xl font-semibold">{title}</h2>
          <button
            className="flex h-11 w-11 items-center justify-center rounded-full bg-slate-800"
            onClick={onClose}
            aria-label="Close"
          >
            <Icon name="close" className="h-6 w-6" />
          </button>
        </header>
        {children}
      </div>
    </dialog>
  )
}

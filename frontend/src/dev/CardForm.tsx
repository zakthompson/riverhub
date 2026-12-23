import type { FormEvent } from 'react'
import type { Card } from './api'

interface CardFormProps {
  card?: Card
  onSave: (card: Card) => void
  onCancel: () => void
}

/** Adds a card, or edits the given one. */
export function CardForm({ card, onSave, onCancel }: CardFormProps) {
  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const name = String(form.get('name')).trim()
    const data = String(form.get('data')).trim()
    if (!name || !data) return

    onSave({ id: card?.id ?? Date.now().toString(), type: card?.type ?? 'sonos', name, data })
  }

  return (
    <form onSubmit={handleSubmit} className="flex flex-col gap-3 rounded-md bg-slate-700/50 p-3">
      <label className="text-sm">
        Name
        <input
          name="name"
          className="dev-field mt-1"
          defaultValue={card?.name ?? ''}
          pattern=".*\S.*"
          required
          autoFocus
        />
      </label>
      <label className="text-sm">
        Link or Sonos favorite name
        <input
          name="data"
          className="dev-field mt-1"
          defaultValue={typeof card?.data === 'string' ? card.data : ''}
          pattern=".*\S.*"
          required
        />
      </label>
      <div className="flex gap-2">
        <button type="submit" className="dev-button dev-button-primary">
          Save
        </button>
        <button type="button" className="dev-button" onClick={onCancel}>
          Cancel
        </button>
      </div>
    </form>
  )
}

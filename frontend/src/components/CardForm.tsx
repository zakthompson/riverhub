import type { FormEvent } from 'react'
import type { Card } from '../services/api'

const STORED_PREFIX = /^(url|title):/

interface CardFormProps {
  card?: Card
  isSaving: boolean
  onSave: (values: Pick<Card, 'name' | 'data'>) => void
  onCancel: () => void
}

/** Adds a card, or edits the given one. */
export function CardForm({ card, isSaving, onSave, onCancel }: CardFormProps) {
  const storedData = typeof card?.data === 'string' ? card.data : ''
  const shownData = storedData.replace(STORED_PREFIX, '')

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const name = String(form.get('name')).trim()
    const data = String(form.get('data')).trim()
    if (!name || !data) return

    // The backend works out what a new value is, but a stored prefix is certain
    onSave({ name, data: data === shownData ? storedData : data })
  }

  return (
    <form onSubmit={handleSubmit} className="flex flex-col gap-3 rounded-md bg-slate-700/50 p-3">
      <label className="text-sm">
        Name
        <input
          name="name"
          className="field mt-1"
          defaultValue={card?.name ?? ''}
          pattern=".*\S.*"
          autoComplete="off"
          required
          autoFocus
        />
      </label>
      <label className="text-sm">
        Link or Sonos favorite name
        <input
          name="data"
          className="field mt-1"
          defaultValue={shownData}
          pattern=".*\S.*"
          autoCapitalize="off"
          autoComplete="off"
          required
        />
      </label>
      <div className="flex gap-2">
        <button type="submit" className="button button-primary" disabled={isSaving}>
          Save
        </button>
        <button type="button" className="button" onClick={onCancel}>
          Cancel
        </button>
      </div>
    </form>
  )
}

import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { CardForm } from '../components/CardForm'
import { ErrorText } from '../components/ErrorText'
import { deleteCard, getCards, saveCard, type Card } from '../services/api'
import { POLL_INTERVAL_MS, pullCards, tapOnReader } from './api'

const NEW_CARD = 'new'

const newCardId = () => Date.now().toString()

export function CardList() {
  const queryClient = useQueryClient()
  const [editing, setEditing] = useState<string | null>(null)

  const cards = useQuery({
    queryKey: ['cards'],
    queryFn: getCards,
    // The file can also be edited by hand
    refetchInterval: POLL_INTERVAL_MS,
  })

  const refresh = () => queryClient.invalidateQueries({ queryKey: ['cards'] })
  const pull = useMutation({ mutationFn: pullCards, onSuccess: refresh })
  const tap = useMutation({ mutationFn: tapOnReader })
  const remove = useMutation({ mutationFn: deleteCard, onSuccess: refresh })
  const save = useMutation({
    mutationFn: saveCard,
    onSuccess: async () => {
      await refresh()
      setEditing(null)
    },
  })

  const edit = (id: string | null) => {
    save.reset()
    setEditing(id)
  }

  const form = (card?: Card) => (
    <>
      <CardForm
        card={card}
        isSaving={save.isPending}
        onSave={(values) => save.mutate({ id: newCardId(), type: 'sonos', ...card, ...values })}
        onCancel={() => edit(null)}
      />
      <ErrorText errors={[save.error]} />
    </>
  )

  return (
    <section className="flex min-h-0 flex-1 flex-col gap-3">
      <div className="flex items-center justify-between">
        <h2 className="text-lg font-semibold">Cards</h2>
        <button className="button" onClick={() => pull.mutate()} disabled={pull.isPending}>
          {pull.isPending ? 'Pulling…' : 'Pull from hub'}
        </button>
      </div>
      {pull.data && (
        <p role="status" className="text-sm text-slate-400">
          Pulled {pull.data.pulled} cards from the hub
        </p>
      )}
      <ErrorText errors={[pull.error, tap.error, remove.error, cards.error]} />

      <ul className="-mr-3 flex min-h-0 flex-col gap-2 overflow-y-auto pr-3">
        {cards.data?.map((card) => (
          <li key={card.id}>
            {editing === card.id ? (
              form(card)
            ) : (
              <CardRow
                card={card}
                onTap={() => tap.mutate(card.id)}
                onEdit={() => edit(card.id)}
                onRemove={() => remove.mutate(card.id)}
              />
            )}
          </li>
        ))}
        {cards.data?.length === 0 && (
          <li className="text-sm text-slate-400">
            No cards yet. Pull them from the hub or add one.
          </li>
        )}
      </ul>

      {editing === NEW_CARD ? (
        form()
      ) : (
        <div className="flex gap-2">
          <button className="button flex-1" onClick={() => edit(NEW_CARD)}>
            Add card
          </button>
          <button className="button flex-1" onClick={() => tap.mutate(newCardId())}>
            Tap unknown card
          </button>
        </div>
      )}
    </section>
  )
}

interface CardRowProps {
  card: Card
  onTap: () => void
  onEdit: () => void
  onRemove: () => void
}

function CardRow({ card, onTap, onEdit, onRemove }: CardRowProps) {
  const label = card.name || card.id
  const isEditable = typeof card.data === 'string'

  return (
    <div className="flex items-center gap-2">
      <span className="min-w-0 flex-1 truncate" title={label}>
        {label}
      </span>
      <button className="button button-primary" onClick={onTap} aria-label={`Tap ${label}`}>
        Tap
      </button>
      <button
        className="button"
        onClick={onEdit}
        disabled={!isEditable}
        title={isEditable ? undefined : 'Edit this one in card-mappings.json'}
        aria-label={`Edit ${label}`}
      >
        Edit
      </button>
      <button className="button" onClick={onRemove} aria-label={`Remove ${label}`}>
        ✕
      </button>
    </div>
  )
}

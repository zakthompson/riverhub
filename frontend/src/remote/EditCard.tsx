import { useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { CardForm } from '../components/CardForm'
import { ErrorText } from '../components/ErrorText'
import { deleteCard, saveCard, type Card } from '../services/api'
import { Sheet } from './Sheet'

export function EditCard({ card, onClose }: { card: Card; onClose: () => void }) {
  const queryClient = useQueryClient()
  const [isConfirming, setIsConfirming] = useState(false)

  const onSuccess = async () => {
    await queryClient.invalidateQueries({ queryKey: ['cards'] })
    onClose()
  }
  const save = useMutation({ mutationFn: saveCard, onSuccess })
  const remove = useMutation({ mutationFn: deleteCard, onSuccess })

  return (
    <Sheet title="Edit card" onClose={onClose}>
      {typeof card.data === 'string' ? (
        <CardForm
          card={card}
          isSaving={save.isPending}
          onSave={(values) => save.mutate({ ...card, ...values })}
          onCancel={onClose}
        />
      ) : (
        <p className="text-slate-300">
          {card.name || 'This card'} can only be edited in card-mappings.json on the hub.
        </p>
      )}
      <ErrorText errors={[save.error, remove.error]} />

      {isConfirming ? (
        <div role="alert" className="flex flex-col gap-3 rounded-md bg-red-950 p-3">
          <p>Delete {card.name || 'this card'}? Tapping it will no longer do anything.</p>
          <div className="flex gap-2">
            <button
              className="button bg-red-600 hover:bg-red-500"
              onClick={() => remove.mutate(card.id)}
              disabled={remove.isPending}
            >
              Delete
            </button>
            <button className="button" onClick={() => setIsConfirming(false)}>
              Keep
            </button>
          </div>
        </div>
      ) : (
        <button className="button self-start text-red-300" onClick={() => setIsConfirming(true)}>
          Delete card
        </button>
      )}
    </Sheet>
  )
}

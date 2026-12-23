import { useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { CardForm } from '../components/CardForm'
import { ErrorText } from '../components/ErrorText'
import { useHubMessages } from '../hooks/useHubMessages'
import { saveCard } from '../services/api'
import { Sheet } from './Sheet'

interface AddCardProps {
  /** Null until a new card has been tapped on the hub, the only thing that can read one */
  cardId: string | null
  onClose: () => void
}

export function AddCard({ cardId, onClose }: AddCardProps) {
  const queryClient = useQueryClient()
  const [knownCard, setKnownCard] = useState<string | null>(null)
  const save = useMutation({
    mutationFn: saveCard,
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ['cards'] })
      onClose()
    },
  })

  useHubMessages((message) => {
    if (message.type === 'card_read' && !message.error) {
      setKnownCard(message.name || `card ${message.cardId}`)
    }
  })

  return (
    <Sheet title="Add a card" onClose={onClose}>
      {cardId ? (
        <>
          <CardForm
            isSaving={save.isPending}
            onSave={(values) => save.mutate({ id: cardId, type: 'sonos', ...values })}
            onCancel={onClose}
          />
          <ErrorText errors={[save.error]} />
        </>
      ) : (
        <div role="status" className="flex flex-col gap-2">
          <p>Tap the new card on the hub.</p>
          {knownCard && (
            <p className="text-amber-300">
              That one is already set up as {knownCard}. Try a different card.
            </p>
          )}
        </div>
      )}
    </Sheet>
  )
}

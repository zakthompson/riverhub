import { useMutation, useQuery } from '@tanstack/react-query'
import { ErrorText } from '../components/ErrorText'
import { getCards, tapCard, type Card } from '../services/api'
import type { Feature } from '../types/websocket'
import type { ShowNotice } from './useNotice'

const RETRY_INTERVAL_MS = 5000

const cardLabel = (card: Card) => card.name || `Card ${card.id}`

const sortByLabel = (cards: Card[]) =>
  [...cards].sort((a, b) => cardLabel(a).localeCompare(cardLabel(b)))

interface CardListProps {
  features: Feature[] | null
  onAdd: () => void
  onEdit: (card: Card) => void
  showNotice: ShowNotice
}

export function CardList({ features, onAdd, onEdit, showNotice }: CardListProps) {
  const cards = useQuery({
    queryKey: ['cards'],
    queryFn: getCards,
    select: sortByLabel,
    refetchInterval: (query) => (query.state.status === 'error' ? RETRY_INTERVAL_MS : false),
  })
  const tap = useMutation({
    mutationFn: tapCard,
    onSuccess: ({ ok, message }) => showNotice(message, !ok),
    onError: (error) => showNotice(error.message, true),
  })

  const disabledFeatureFor = (card: Card) =>
    features?.find((feature) => !feature.enabled && feature.cardTypes.includes(card.type))

  return (
    <section className="flex flex-col gap-3">
      <div className="flex items-center justify-between">
        <h2 className="text-lg font-semibold">Cards</h2>
        <button className="button" onClick={onAdd}>
          Add
        </button>
      </div>
      <ErrorText errors={[cards.error]} />

      <ul className="flex flex-col divide-y divide-slate-800">
        {cards.data?.map((card) => {
          const label = cardLabel(card)
          const disabledFeature = disabledFeatureFor(card)
          const isTapping = tap.isPending && tap.variables === card.id

          return (
            <li key={card.id} className="flex items-center gap-2 py-2">
              <div className="min-w-0 flex-1">
                <p className="line-clamp-2">{label}</p>
                {disabledFeature && (
                  <p className="text-sm text-slate-400">{disabledFeature.name} is off</p>
                )}
              </div>
              <button
                className="button button-primary"
                onClick={() => tap.mutate(card.id)}
                disabled={!!disabledFeature || isTapping}
                aria-label={`Tap ${label}`}
              >
                Tap
              </button>
              <button className="button" onClick={() => onEdit(card)} aria-label={`Edit ${label}`}>
                Edit
              </button>
            </li>
          )
        })}
        {cards.data?.length === 0 && (
          <li className="py-2 text-slate-400">No cards yet. Add one to get started.</li>
        )}
      </ul>
    </section>
  )
}

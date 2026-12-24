import type { RoutineId, Routines } from '../routines/items'
import type { Feature } from '../types/websocket'

export interface Card {
  id: string
  type: string
  data: string | object
  name: string | null
}

export async function request<T>(path: string, method = 'GET', body?: object): Promise<T> {
  const response = await fetch(path, {
    method,
    headers: { 'Content-Type': 'application/json' },
    body: body && JSON.stringify(body),
  }).catch(() => {
    throw new Error("Can't reach the hub")
  })

  if (!response.ok) {
    const reply = await response.json().catch(() => null)
    throw new Error(
      typeof reply?.detail === 'string' ? reply.detail : `Request failed (${response.status})`
    )
  }
  return response.json()
}

const cardPath = (id: string) => `/api/cards/${encodeURIComponent(id)}`

export const getCards = async (): Promise<Card[]> => {
  const { cards } = await request<{ cards: Record<string, Omit<Card, 'id'>> }>('/api/cards')
  return Object.entries(cards).map(([id, card]) => ({ id, ...card }))
}

export const saveCard = ({ id, ...card }: Card) => request(cardPath(id), 'POST', card)

export const deleteCard = (id: string) => request(cardPath(id), 'DELETE')

export const tapCard = (id: string) =>
  request<{ ok: boolean; message: string }>(`${cardPath(id)}/tap`, 'POST')

export const getFeatures = async () =>
  (await request<{ features: Feature[] }>('/api/features')).features

export const setFeature = ({ id, enabled }: { id: string; enabled: boolean }) =>
  request<{ features: Feature[]; warnings: string[] }>(
    `/api/features/${encodeURIComponent(id)}`,
    'PUT',
    { enabled }
  )

export const setRoutine = ({ id, items }: { id: RoutineId; items: string[] }) =>
  request<{ routines: Routines; warnings: string[] }>(`/api/routines/${id}`, 'PUT', { items })

export const getSpeakers = async () =>
  (await request<{ speakers: string[] }>('/api/speakers')).speakers

export const selectSpeaker = (name: string) =>
  request<{ name: string; warnings: string[] }>('/api/speaker', 'PUT', { name })

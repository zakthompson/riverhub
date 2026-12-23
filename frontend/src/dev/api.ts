const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8765'

export const POLL_INTERVAL_MS = 2000

export interface Speaker {
  /** null is the simulated speaker */
  name: string | null
  isReachable: boolean
}

export interface SpeakerOption {
  name: string
  needsConfirmation: boolean
}

export interface Card {
  id: string
  type: string
  data: string | object
  name: string | null
}

async function request<T>(path: string, method = 'GET', body?: object): Promise<T> {
  const response = await fetch(`${API_URL}${path}`, {
    method,
    headers: { 'Content-Type': 'application/json' },
    body: body && JSON.stringify(body),
  }).catch(() => {
    throw new Error("Can't reach the dev server")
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

export const getSpeaker = () => request<Speaker>('/dev/speaker')

export const getSpeakerOptions = async () =>
  (await request<{ speakers: SpeakerOption[] }>('/dev/speakers')).speakers

export const selectSpeaker = (selection: { name: string | null; confirmed: boolean }) =>
  request<Speaker>('/dev/speaker', 'PUT', selection)

export const getCards = async (): Promise<Card[]> => {
  const { cards } = await request<{ cards: Record<string, Omit<Card, 'id'>> }>('/api/cards')
  return Object.entries(cards).map(([id, card]) => ({ id, ...card }))
}

export const saveCard = ({ id, ...card }: Card) => request(cardPath(id), 'POST', card)

export const deleteCard = (id: string) => request(cardPath(id), 'DELETE')

export const tapCard = (id: string) => request(`/dev/cards/${encodeURIComponent(id)}/tap`, 'POST')

export const pullCards = () => request<{ pulled: number; total: number }>('/dev/cards/pull', 'POST')

import { request } from '../services/api'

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

export const getSpeaker = () => request<Speaker>('/dev/speaker')

export const getSpeakerOptions = async () =>
  (await request<{ speakers: SpeakerOption[] }>('/dev/speakers')).speakers

export const selectSpeaker = (selection: { name: string | null; confirmed: boolean }) =>
  request<Speaker>('/dev/speaker', 'PUT', selection)

/** Presents the card to the simulated reader, unlike the phone page's remote tap */
export const tapOnReader = (id: string) =>
  request(`/dev/cards/${encodeURIComponent(id)}/tap`, 'POST')

export const pullCards = () => request<{ pulled: number; total: number }>('/dev/cards/pull', 'POST')

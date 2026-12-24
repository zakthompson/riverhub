import type { Routines } from '../routines/items'

// Sonos types
export interface TrackInfo {
  title: string
  artist: string
  album: string
  albumArtUri?: string
  duration?: string
  position?: string
}

export type PlaybackState = 'PLAYING' | 'PAUSED_PLAYBACK' | 'STOPPED' | 'TRANSITIONING'

// Incoming messages (from backend)
export interface CardReadMessage {
  type: 'card_read'
  cardId: string
  data: string | object | null
  timestamp: number
  name?: string | null
  error?: string
  ignored?: boolean
  reason?: string
}

export interface SonosStateMessage {
  type: 'sonos_state'
  isReachable: boolean
  isPlaying: boolean
  currentTrack: TrackInfo | null
  playbackState: PlaybackState
  volume: number
  speakerName: string
}

export interface Feature {
  id: string
  name: string
  description: string
  enabled: boolean
  /** The types of card that do nothing while this is off */
  cardTypes: string[]
}

export interface FeaturesMessage {
  type: 'features'
  features: Feature[]
  /** Music is off, but the speaker couldn't be stopped yet */
  stopPending: boolean
}

export interface RoutinesMessage {
  type: 'routines'
  routines: Routines
}

export interface WriteCompleteMessage {
  type: 'write_complete'
  success: boolean
  error?: string
}

export interface ErrorMessage {
  type: 'error'
  source: string
  message: string
  code?: string
}

export type WebSocketMessage =
  | CardReadMessage
  | SonosStateMessage
  | FeaturesMessage
  | RoutinesMessage
  | WriteCompleteMessage
  | ErrorMessage

// Outgoing messages (to backend)
export interface WriteRequestMessage {
  type: 'write_request'
  data: string
}

export interface SonosPlayUrlMessage {
  type: 'sonos_play_url'
  url: string
}

export interface SonosControlMessage {
  type: 'sonos_play' | 'sonos_pause' | 'sonos_next' | 'sonos_previous' | 'sonos_stop'
}

export interface SonosVolumeMessage {
  type: 'sonos_volume'
  volume: number
}

export type OutgoingMessage =
  | WriteRequestMessage
  | SonosPlayUrlMessage
  | SonosControlMessage
  | SonosVolumeMessage

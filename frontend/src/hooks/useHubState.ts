import { useEffect, useState } from 'react'
import { webSocketClient } from '../services/websocket'
import type { Routines } from '../routines/items'
import type { Feature, SonosStateMessage } from '../types/websocket'

// The backend reports at least every ~15s, even while the speaker is unreachable
const STALE_AFTER_MS = 30000

export const MUSIC = 'music'
export const ROUTINES = 'routines'

export const isFeatureOn = (features: Feature[], id: string) =>
  features.some((feature) => feature.id === id && feature.enabled)

/** A finished or stopped queue still has a track loaded; paused music keeps its controls. */
export const hasMusicLoaded = (speaker: SonosStateMessage) =>
  !!speaker.currentTrack && speaker.playbackState !== 'STOPPED'

interface HubState {
  speaker: SonosStateMessage | null
  features: Feature[] | null
  routines: Routines | null
  isStopPending: boolean
}

const UNKNOWN: HubState = {
  speaker: null,
  features: null,
  routines: null,
  isStopPending: false,
}

/** Latest state of the hub. Whatever we can't vouch for is null. */
export function useHubState(): HubState {
  const [hubState, setHubState] = useState(UNKNOWN)

  useEffect(() => {
    let staleTimer: ReturnType<typeof setTimeout>

    const clearState = () => setHubState(UNKNOWN)
    const restartStaleTimer = () => {
      clearTimeout(staleTimer)
      staleTimer = setTimeout(startOver, STALE_AFTER_MS)
    }
    const startOver = () => {
      clearState()
      webSocketClient.reconnect()
      restartStaleTimer()
    }
    // A phone that was asleep may still hold a connection that died long ago
    const handleVisibilityChange = () => {
      if (document.visibilityState === 'visible') startOver()
    }

    const unsubscribeMessage = webSocketClient.onMessage((message) => {
      if (message.type === 'features') {
        setHubState((current) => ({
          ...current,
          features: message.features,
          isStopPending: message.stopPending,
        }))
      } else if (message.type === 'routines') {
        setHubState((current) => ({ ...current, routines: message.routines }))
      } else if (message.type === 'sonos_state') {
        setHubState((current) => ({ ...current, speaker: message }))
        restartStaleTimer()
      }
    })
    const unsubscribeDisconnect = webSocketClient.onDisconnect(clearState)
    document.addEventListener('visibilitychange', handleVisibilityChange)

    webSocketClient.connect()
    restartStaleTimer()

    return () => {
      clearTimeout(staleTimer)
      unsubscribeMessage()
      unsubscribeDisconnect()
      document.removeEventListener('visibilitychange', handleVisibilityChange)
      webSocketClient.disconnect()
    }
  }, [])

  return hubState
}

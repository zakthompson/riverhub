import { useEffect, useState } from 'react'
import { webSocketClient } from '../services/websocket'
import type { SonosStateMessage } from '../types/websocket'

// The backend reports at least every ~15s, even while the speaker is unreachable
const STALE_AFTER_MS = 30000

/** Latest speaker state, or null whenever we can't vouch for it. */
export function useSonosState(): SonosStateMessage | null {
  const [sonosState, setSonosState] = useState<SonosStateMessage | null>(null)

  useEffect(() => {
    const clearState = () => setSonosState(null)

    const handleStale = () => {
      clearState()
      webSocketClient.reconnect()
      staleTimer = setTimeout(handleStale, STALE_AFTER_MS)
    }
    let staleTimer = setTimeout(handleStale, STALE_AFTER_MS)

    const unsubscribeMessage = webSocketClient.onMessage((message) => {
      if (message.type !== 'sonos_state') return
      setSonosState(message)
      clearTimeout(staleTimer)
      staleTimer = setTimeout(handleStale, STALE_AFTER_MS)
    })
    const unsubscribeDisconnect = webSocketClient.onDisconnect(clearState)

    webSocketClient.connect()

    return () => {
      clearTimeout(staleTimer)
      unsubscribeMessage()
      unsubscribeDisconnect()
      webSocketClient.disconnect()
    }
  }, [])

  return sonosState
}

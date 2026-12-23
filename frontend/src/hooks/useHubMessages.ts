import { useEffect, useEffectEvent } from 'react'
import { webSocketClient } from '../services/websocket'
import type { WebSocketMessage } from '../types/websocket'

/** Reacts to messages from the hub. The page's useHubState keeps the connection open. */
export function useHubMessages(handler: (message: WebSocketMessage) => void) {
  const onMessage = useEffectEvent(handler)
  useEffect(() => webSocketClient.onMessage((message) => onMessage(message)), [])
}

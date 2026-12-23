import type { WebSocketMessage, OutgoingMessage } from '../types/websocket'

type MessageHandler = (message: WebSocketMessage) => void
type DisconnectHandler = () => void

const DEFAULT_URL = 'ws://localhost:8765/ws'
const MIN_RECONNECT_DELAY_MS = 1000
const MAX_RECONNECT_DELAY_MS = 10000

/** WebSocket that keeps reconnecting until told to stop: nobody is around to refresh a kiosk. */
export class WebSocketClient {
  private ws: WebSocket | null = null
  private messageHandlers = new Set<MessageHandler>()
  private disconnectHandlers = new Set<DisconnectHandler>()
  private reconnectDelay = MIN_RECONNECT_DELAY_MS
  private reconnectTimeout: ReturnType<typeof setTimeout> | undefined
  private readonly url: string

  constructor(url: string) {
    this.url = url
  }

  connect(): void {
    if (this.ws) return

    const ws = new WebSocket(this.url)
    this.ws = ws

    ws.onopen = () => {
      this.reconnectDelay = MIN_RECONNECT_DELAY_MS
    }

    ws.onmessage = (event) => {
      try {
        const message = JSON.parse(event.data) as WebSocketMessage
        this.messageHandlers.forEach((handler) => handler(message))
      } catch (error) {
        console.error('Failed to handle WebSocket message:', error)
      }
    }

    ws.onclose = () => {
      this.ws = null
      this.disconnectHandlers.forEach((handler) => handler())
      this.reconnectTimeout = setTimeout(() => this.connect(), this.reconnectDelay)
      this.reconnectDelay = Math.min(this.reconnectDelay * 2, MAX_RECONNECT_DELAY_MS)
    }
  }

  disconnect(): void {
    clearTimeout(this.reconnectTimeout)
    if (this.ws) {
      this.ws.onmessage = null
      this.ws.onclose = null
      this.ws.close()
      this.ws = null
    }
  }

  reconnect(): void {
    this.disconnect()
    this.connect()
  }

  send(message: OutgoingMessage): void {
    if (this.ws?.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify(message))
    } else {
      console.error('WebSocket is not connected. Cannot send message.')
    }
  }

  onMessage(handler: MessageHandler): () => void {
    this.messageHandlers.add(handler)
    return () => this.messageHandlers.delete(handler)
  }

  onDisconnect(handler: DisconnectHandler): () => void {
    this.disconnectHandlers.add(handler)
    return () => this.disconnectHandlers.delete(handler)
  }
}

export const webSocketClient = new WebSocketClient(import.meta.env.VITE_WS_URL || DEFAULT_URL)

import { useEffect, useState } from 'react'
import { webSocketClient } from '../services/websocket'
import type { CardReadMessage, ErrorMessage } from '../types/websocket'

type TapMessage = CardReadMessage | ErrorMessage

function describe(message: TapMessage): string {
  if (message.type === 'error') return message.message

  const card = message.name || `Card ${message.cardId}`
  if (message.ignored) return `${card}: ${message.reason}`
  return message.error ? `Card ${message.cardId} isn't registered` : `Tapped ${card}`
}

export function TapStatus() {
  const [message, setMessage] = useState<TapMessage | null>(null)

  useEffect(() => {
    const unsubscribe = webSocketClient.onMessage((incoming) => {
      if (incoming.type === 'card_read' || incoming.type === 'error') setMessage(incoming)
    })
    webSocketClient.connect()

    return () => {
      unsubscribe()
      webSocketClient.disconnect()
    }
  }, [])

  const failed = message?.type === 'error' || !!message?.error

  return (
    <div className="text-center">
      <p role="status" className={failed ? 'text-red-400' : 'text-slate-200'}>
        {message ? describe(message) : 'No card tapped yet'}
      </p>
      <p className="mt-1 text-sm text-slate-400">
        Tapping the same card again within about 2 seconds does nothing, as on the hub.
      </p>
    </div>
  )
}

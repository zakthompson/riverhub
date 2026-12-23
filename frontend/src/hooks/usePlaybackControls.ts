import { webSocketClient } from '../services/websocket'
import type { SonosControlMessage, SonosStateMessage } from '../types/websocket'
import { useOptimisticValue } from './useOptimisticValue'

const VOLUME_STEP = 2

/** Playback commands, and the values they should lead to before the speaker confirms. */
export function usePlaybackControls(speaker: SonosStateMessage) {
  const [isPlaying, setIsPlaying] = useOptimisticValue(speaker.isPlaying)
  const [volume, setVolume] = useOptimisticValue(speaker.volume)

  const command = (type: SonosControlMessage['type']) => () => webSocketClient.send({ type })

  const changeVolume = (delta: number) => {
    const newVolume = Math.max(0, Math.min(100, volume + delta))
    setVolume(newVolume)
    webSocketClient.send({ type: 'sonos_volume', volume: newVolume })
  }

  return {
    isPlaying,
    volume,
    togglePlay: () => {
      setIsPlaying(!isPlaying)
      webSocketClient.send({ type: isPlaying ? 'sonos_pause' : 'sonos_play' })
    },
    stop: command('sonos_stop'),
    next: command('sonos_next'),
    previous: command('sonos_previous'),
    volumeUp: () => changeVolume(VOLUME_STEP),
    volumeDown: () => changeVolume(-VOLUME_STEP),
  }
}

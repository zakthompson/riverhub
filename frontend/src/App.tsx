import { useSonosState } from './hooks/useSonosState'
import { MediaControls } from './components/MediaControls'
import { Clock } from './components/Clock'
import { SpeakerUnreachable } from './components/SpeakerUnreachable'
import { webSocketClient } from './services/websocket'

function App() {
  const sonosState = useSonosState()

  if (!sonosState?.isReachable) {
    return (
      <>
        <Clock />
        <SpeakerUnreachable />
      </>
    )
  }

  // A finished or stopped queue still has a track loaded; paused music keeps its controls
  if (!sonosState.currentTrack || sonosState.playbackState === 'STOPPED') {
    return <Clock />
  }

  return (
    <MediaControls
      sonosState={sonosState}
      onPlay={() => webSocketClient.send({ type: 'sonos_play' })}
      onPause={() => webSocketClient.send({ type: 'sonos_pause' })}
      onNext={() => webSocketClient.send({ type: 'sonos_next' })}
      onPrevious={() => webSocketClient.send({ type: 'sonos_previous' })}
      onStop={() => webSocketClient.send({ type: 'sonos_stop' })}
      onVolumeChange={(volume) => webSocketClient.send({ type: 'sonos_volume', volume })}
    />
  )
}

export default App

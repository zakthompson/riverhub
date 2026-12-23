import { Clock } from './components/Clock'
import { MediaControls } from './components/MediaControls'
import { SpeakerUnreachable } from './components/SpeakerUnreachable'
import { hasMusicLoaded, isFeatureOn, MUSIC, useHubState } from './hooks/useHubState'

function App() {
  const { speaker, features } = useHubState()

  if (features && !isFeatureOn(features, MUSIC)) return <Clock />

  if (!features || !speaker?.isReachable) {
    return (
      <>
        <Clock />
        <SpeakerUnreachable />
      </>
    )
  }

  return hasMusicLoaded(speaker) ? <MediaControls speaker={speaker} /> : <Clock />
}

export default App

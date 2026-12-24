import { useState } from 'react'
import { Clock } from './components/Clock'
import { MediaControls } from './components/MediaControls'
import { SpeakerUnreachable } from './components/SpeakerUnreachable'
import { hasMusicLoaded, isFeatureOn, MUSIC, ROUTINES, useHubState } from './hooks/useHubState'
import { Dock } from './routines/Dock'
import { RoutinesScreen } from './routines/RoutinesScreen'

function App() {
  const { speaker, features, routines } = useHubState()
  const [isInRoutines, setIsInRoutines] = useState(false)

  // Losing touch with the hub mustn't interrupt a routine, so only a known "off" does
  const areRoutinesOff = !!features && !isFeatureOn(features, ROUTINES)
  if (isInRoutines && areRoutinesOff) setIsInRoutines(false)

  if (isInRoutines) {
    return <RoutinesScreen routines={routines} onExit={() => setIsInRoutines(false)} />
  }

  const isMusicOff = !!features && !isFeatureOn(features, MUSIC)
  const isSpeakerKnown = !!features && !!speaker?.isReachable

  if (!isMusicOff && isSpeakerKnown && hasMusicLoaded(speaker)) {
    return <MediaControls speaker={speaker} />
  }

  return (
    <>
      <Clock />
      {features && !areRoutinesOff && <Dock onOpenRoutines={() => setIsInRoutines(true)} />}
      {!isMusicOff && !isSpeakerKnown && <SpeakerUnreachable />}
    </>
  )
}

export default App

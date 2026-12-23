import { Icon } from '../components/Icon'
import { hasMusicLoaded, isFeatureOn, MUSIC } from '../hooks/useHubState'
import { usePlaybackControls } from '../hooks/usePlaybackControls'
import type { Feature, SonosStateMessage } from '../types/websocket'

interface NowPlayingProps {
  speaker: SonosStateMessage | null
  features: Feature[] | null
}

export function NowPlaying({ speaker, features }: NowPlayingProps) {
  if (!features) return <StatusLine text="Connecting to the hub…" />
  if (!isFeatureOn(features, MUSIC)) return <StatusLine text="Music is off" />
  if (!speaker) return <StatusLine text="Looking for the speaker…" />
  if (!speaker.isReachable) {
    return <StatusLine text={`${speaker.speakerName} can't be reached right now`} />
  }
  if (!hasMusicLoaded(speaker)) return <StatusLine text="Nothing playing" />

  return <Playback speaker={speaker} />
}

function StatusLine({ text }: { text: string }) {
  return (
    <p role="status" className="rounded-2xl bg-slate-800 p-4 text-slate-300">
      {text}
    </p>
  )
}

const ROUND_BUTTON =
  'flex h-12 w-12 items-center justify-center rounded-full bg-white/10 active:bg-white/25'

function Playback({ speaker }: { speaker: SonosStateMessage }) {
  const { isPlaying, volume, togglePlay, stop, next, previous, volumeUp, volumeDown } =
    usePlaybackControls(speaker)
  const { currentTrack } = speaker

  return (
    <section
      aria-label="Now playing"
      className="flex flex-col gap-4 rounded-2xl bg-gradient-to-br from-pink-900 to-pink-600 p-4"
    >
      <div className="flex items-center gap-4">
        {currentTrack?.albumArtUri ? (
          <img
            src={currentTrack.albumArtUri}
            alt=""
            className="h-16 w-16 flex-none rounded-lg object-cover"
          />
        ) : (
          <div className="flex h-16 w-16 flex-none items-center justify-center rounded-lg bg-black/25">
            <Icon name="music" className="h-8 w-8 text-white/60" strokeWidth={1.5} />
          </div>
        )}
        <div className="min-w-0">
          <p className="line-clamp-2 font-semibold">{currentTrack?.title}</p>
          <p className="truncate text-sm text-pink-100">{currentTrack?.artist}</p>
        </div>
      </div>

      <div className="flex items-center justify-center gap-5">
        <button className={ROUND_BUTTON} onClick={previous} aria-label="Previous track">
          <Icon name="previous" className="h-6 w-6" />
        </button>
        <button
          className="flex h-16 w-16 items-center justify-center rounded-full bg-white text-pink-600 active:bg-pink-100"
          onClick={togglePlay}
          aria-label={isPlaying ? 'Pause' : 'Play'}
        >
          <Icon name={isPlaying ? 'pause' : 'play'} className="h-9 w-9" />
        </button>
        <button className={ROUND_BUTTON} onClick={stop} aria-label="Stop">
          <Icon name="stop" className="h-6 w-6" />
        </button>
        <button className={ROUND_BUTTON} onClick={next} aria-label="Next track">
          <Icon name="next" className="h-6 w-6" />
        </button>
      </div>

      <div className="flex items-center justify-between">
        <button className={ROUND_BUTTON} onClick={volumeDown} aria-label="Volume down">
          <Icon name="minus" className="h-6 w-6" />
        </button>
        <span className="font-medium">Volume {volume}%</span>
        <button className={ROUND_BUTTON} onClick={volumeUp} aria-label="Volume up">
          <Icon name="plus" className="h-6 w-6" />
        </button>
      </div>
    </section>
  )
}

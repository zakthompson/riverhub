import { usePlaybackControls } from '../hooks/usePlaybackControls'
import type { SonosStateMessage } from '../types/websocket'
import { Icon } from './Icon'

export function MediaControls({ speaker }: { speaker: SonosStateMessage }) {
  const { isPlaying, volume, togglePlay, stop, next, previous, volumeUp, volumeDown } =
    usePlaybackControls(speaker)
  const { currentTrack } = speaker

  return (
    <div className="relative flex h-screen items-center justify-center bg-gradient-to-br from-pink-900 via-pink-500 to-pink-900 p-8 text-white">
      {/* Back Button */}
      <button
        onClick={stop}
        className="absolute top-8 left-8 flex h-12 w-12 items-center justify-center rounded-full bg-white/10 backdrop-blur-sm transition-all hover:bg-white/20 active:scale-95"
        aria-label="Stop and return to clock"
      >
        <Icon name="close" className="h-6 w-6" />
      </button>

      <div className="flex h-full w-full max-w-6xl items-center gap-12">
        {/* Left Side - Album Art */}
        <div className="flex h-full flex-1 items-center justify-center">
          {currentTrack?.albumArtUri ? (
            <img
              src={currentTrack.albumArtUri}
              alt={currentTrack.album || 'Album art'}
              className="max-h-full w-full max-w-lg rounded-3xl object-contain shadow-2xl"
            />
          ) : (
            <div className="flex aspect-square w-full max-w-lg items-center justify-center rounded-3xl bg-gray-800 shadow-2xl">
              <Icon name="music" className="h-32 w-32 text-gray-600" strokeWidth={1.5} />
            </div>
          )}
        </div>

        {/* Right Side - Controls and Info */}
        <div className="flex flex-1 flex-col justify-center gap-8">
          {/* Track Info */}
          {currentTrack && (
            <div className="text-left">
              <h2 className="mb-2 line-clamp-2 text-4xl font-bold">{currentTrack.title}</h2>
              <p className="line-clamp-1 text-2xl text-gray-300">{currentTrack.artist}</p>
              {currentTrack.album && (
                <p className="line-clamp-1 text-xl text-gray-400">{currentTrack.album}</p>
              )}
            </div>
          )}

          {/* Playback Controls */}
          <div className="flex items-center gap-6">
            <button
              onClick={previous}
              className="flex h-20 w-20 items-center justify-center rounded-full bg-white/10 backdrop-blur-sm transition-all hover:bg-white/20 active:scale-95"
              aria-label="Previous track"
            >
              <Icon name="previous" className="h-10 w-10" />
            </button>

            <button
              onClick={togglePlay}
              className="flex h-28 w-28 items-center justify-center rounded-full bg-white text-pink-500 shadow-xl transition-all hover:scale-105 active:scale-95"
              aria-label={isPlaying ? 'Pause' : 'Play'}
            >
              {isPlaying ? (
                <Icon name="pause" className="h-14 w-14" />
              ) : (
                <Icon name="play" className="h-14 w-14" />
              )}
            </button>

            <button
              onClick={next}
              className="flex h-20 w-20 items-center justify-center rounded-full bg-white/10 backdrop-blur-sm transition-all hover:bg-white/20 active:scale-95"
              aria-label="Next track"
            >
              <Icon name="next" className="h-10 w-10" />
            </button>
          </div>

          {/* Volume Control */}
          <div className="rounded-2xl bg-white/10 p-6 backdrop-blur-sm">
            <div className="mb-4 flex items-center justify-between">
              <div className="flex items-center gap-3">
                <Icon name="volume" className="h-6 w-6" />
                <span className="text-lg font-semibold">Volume</span>
              </div>
              <span className="text-2xl font-bold">{volume}%</span>
            </div>
            <div className="flex items-center gap-4">
              <button
                onClick={volumeDown}
                className="flex h-16 w-16 items-center justify-center rounded-full bg-white/10 transition-all hover:bg-white/20 active:scale-95"
                aria-label="Volume down"
              >
                <Icon name="minus" className="h-8 w-8" />
              </button>
              <div className="relative flex-1">
                <div
                  className="h-3 rounded-full bg-white/20"
                  style={{
                    background: `linear-gradient(to right, white ${volume}%, rgba(255,255,255,0.2) ${volume}%)`,
                  }}
                />
              </div>
              <button
                onClick={volumeUp}
                className="flex h-16 w-16 items-center justify-center rounded-full bg-white/10 transition-all hover:bg-white/20 active:scale-95"
                aria-label="Volume up"
              >
                <Icon name="plus" className="h-8 w-8" />
              </button>
            </div>
          </div>

          {/* Speaker Name */}
          <div className="text-left text-sm text-gray-400">Playing on {speaker.speakerName}</div>
        </div>
      </div>
    </div>
  )
}

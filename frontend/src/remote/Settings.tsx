import { ErrorText } from '../components/ErrorText'
import type { Feature } from '../types/websocket'
import { Sheet } from './Sheet'
import { SpeakerSetting } from './SpeakerSetting'
import { StopWarning } from './StopWarning'

interface SettingsProps {
  features: Feature[] | null
  isSwitching: boolean
  onSwitch: (change: { id: string; enabled: boolean }) => void
  speakerName: string | null
  switchingTo: string | null
  onSelectSpeaker: (name: string) => void
  onClose: () => void
  isStopPending: boolean
  errors: (Error | null)[]
}

export function Settings({
  features,
  isSwitching,
  isStopPending,
  errors,
  onSwitch,
  speakerName,
  switchingTo,
  onSelectSpeaker,
  onClose,
}: SettingsProps) {
  return (
    <Sheet title="Settings" onClose={onClose}>
      {!features && <p role="status">Connecting to the hub…</p>}
      <ul className="flex flex-col gap-4">
        {features?.map(({ id, name, description, enabled }) => (
          <li key={id}>
            <button
              role="switch"
              aria-checked={enabled}
              aria-label={name}
              className="flex min-h-11 w-full items-center justify-between gap-4 text-left disabled:opacity-60"
              onClick={() => onSwitch({ id, enabled: !enabled })}
              disabled={isSwitching}
            >
              <span>
                <span className="block font-medium">{name}</span>
                <span className="block text-sm text-slate-400">{description}</span>
              </span>
              <span
                className={`flex h-8 w-14 flex-none rounded-full p-1 transition-colors ${enabled ? 'bg-pink-600' : 'bg-slate-600'}`}
              >
                <span
                  className={`h-6 w-6 rounded-full bg-white transition-transform ${enabled ? 'translate-x-6' : ''}`}
                />
              </span>
            </button>
          </li>
        ))}
      </ul>
      {speakerName && (
        <SpeakerSetting
          current={speakerName}
          switchingTo={switchingTo}
          onSelect={onSelectSpeaker}
        />
      )}
      {isStopPending && <StopWarning />}
      <ErrorText errors={errors} />
    </Sheet>
  )
}

import { ErrorText } from '../components/ErrorText'
import { FeatureSwitches } from '../components/FeatureSwitches'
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
      {features && (
        <FeatureSwitches features={features} isSwitching={isSwitching} onSwitch={onSwitch} />
      )}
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

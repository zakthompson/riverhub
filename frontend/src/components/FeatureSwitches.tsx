import type { Feature } from '../types/websocket'
import { SwitchTrack } from './SwitchTrack'

interface FeatureSwitchesProps {
  features: Feature[]
  isSwitching: boolean
  onSwitch: (change: { id: string; enabled: boolean }) => void
}

export function FeatureSwitches({ features, isSwitching, onSwitch }: FeatureSwitchesProps) {
  return (
    <ul className="flex flex-col gap-4">
      {features.map(({ id, name, description, enabled }) => (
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
            <SwitchTrack isOn={enabled} />
          </button>
        </li>
      ))}
    </ul>
  )
}

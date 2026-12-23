import { Icon } from './Icon'

/** Unobtrusive corner icon: a speaker with a slash through it. */
export function SpeakerUnreachable() {
  return (
    <div
      role="status"
      aria-label="Speaker unreachable"
      className="fixed right-6 bottom-6 animate-pulse text-gray-400"
    >
      <Icon name="speakerOff" className="h-10 w-10" strokeWidth={1.5} />
    </div>
  )
}

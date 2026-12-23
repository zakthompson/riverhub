import { useQuery } from '@tanstack/react-query'
import { ErrorText } from '../components/ErrorText'
import { getSpeakers } from '../services/api'

interface SpeakerSettingProps {
  current: string
  /** The speaker being switched to, if any */
  switchingTo: string | null
  onSelect: (name: string) => void
}

export function SpeakerSetting({ current, switchingTo, onSelect }: SpeakerSettingProps) {
  const speakers = useQuery({ queryKey: ['speakers'], queryFn: getSpeakers })

  const names = speakers.data ?? []
  // The current speaker may be unplugged, and so missing from the search
  const choices = names.includes(current) ? names : [current, ...names]

  return (
    <section className="flex flex-col gap-2">
      <label htmlFor="speaker" className="font-medium">
        Speaker
      </label>
      <div className="flex gap-2">
        <select
          id="speaker"
          className="field"
          value={switchingTo ?? current}
          disabled={switchingTo !== null}
          onChange={(event) => onSelect(event.target.value)}
        >
          {choices.map((name) => (
            <option key={name}>{name}</option>
          ))}
        </select>
        <button
          className="button"
          onClick={() => speakers.refetch()}
          disabled={speakers.isFetching || switchingTo !== null}
        >
          {speakers.isFetching ? 'Searching…' : 'Refresh'}
        </button>
      </div>
      <p role="status" className="text-sm text-slate-400">
        {switchingTo
          ? `Switching to ${switchingTo}…`
          : 'Where cards play. Switching stops the music on the old speaker.'}
      </p>
      <ErrorText errors={[speakers.error]} />
    </section>
  )
}

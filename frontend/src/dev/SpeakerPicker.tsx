import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { getSpeaker, getSpeakerOptions, POLL_INTERVAL_MS, selectSpeaker } from './api'
import { ErrorText } from './ErrorText'

const NONE = ''

export function SpeakerPicker() {
  const queryClient = useQueryClient()
  const [toConfirm, setToConfirm] = useState<string | null>(null)

  const speaker = useQuery({
    queryKey: ['speaker'],
    queryFn: getSpeaker,
    refetchInterval: POLL_INTERVAL_MS,
  })
  const options = useQuery({
    queryKey: ['speakerOptions'],
    queryFn: getSpeakerOptions,
    staleTime: Infinity,
    // Searching the network is slow, so only repeat it until it works
    refetchInterval: (query) => (query.state.status === 'error' ? POLL_INTERVAL_MS : false),
  })
  const select = useMutation({
    mutationFn: selectSpeaker,
    // A poll already under way would bring back the old speaker
    onMutate: () => queryClient.cancelQueries({ queryKey: ['speaker'] }),
    onSuccess: (selected) => queryClient.setQueryData(['speaker'], selected),
  })

  const current = speaker.data?.name ?? null
  const shown = select.isPending ? select.variables.name : current
  const names = (options.data ?? []).map((option) => option.name)
  const choices = current && !names.includes(current) ? [current, ...names] : names

  const choose = (value: string) => {
    const name = value === NONE ? null : value
    const option = options.data?.find((candidate) => candidate.name === name)
    if (option?.needsConfirmation) {
      setToConfirm(name)
    } else {
      setToConfirm(null)
      select.mutate({ name, confirmed: false })
    }
  }

  const confirm = () => {
    select.mutate({ name: toConfirm, confirmed: true })
    setToConfirm(null)
  }

  return (
    <section className="flex flex-col gap-3">
      <label htmlFor="speaker" className="text-lg font-semibold">
        Speaker
      </label>
      <div className="flex gap-2">
        <select
          id="speaker"
          className="dev-field"
          value={toConfirm ?? shown ?? NONE}
          disabled={!speaker.data || select.isPending}
          onChange={(event) => choose(event.target.value)}
        >
          <option value={NONE}>None (simulated)</option>
          {choices.map((name) => (
            <option key={name}>{name}</option>
          ))}
        </select>
        <button
          className="dev-button"
          onClick={() => options.refetch()}
          disabled={options.isFetching}
        >
          {options.isFetching ? 'Searching…' : 'Refresh'}
        </button>
      </div>

      {toConfirm && (
        <div role="alert" className="rounded-md bg-amber-900/60 p-3 text-sm">
          <p>{toConfirm} will play out loud in that room.</p>
          <div className="mt-3 flex gap-2">
            <button className="dev-button dev-button-primary" onClick={confirm}>
              Switch
            </button>
            <button className="dev-button" onClick={() => setToConfirm(null)}>
              Cancel
            </button>
          </div>
        </div>
      )}
      {current && !speaker.data?.isReachable && (
        <p role="status" className="text-sm text-amber-300">
          Looking for {current}…
        </p>
      )}
      {options.data?.length === 0 && (
        <p role="status" className="text-sm text-amber-300">
          No speakers found on this network
        </p>
      )}
      <ErrorText errors={[select.error, speaker.error, options.error]} />
    </section>
  )
}

import { useState } from 'react'
import { useIsMutating, useMutation, useQueryClient } from '@tanstack/react-query'
import type { RoutineId, Routines } from '../routines/items'
import { setRoutine } from '../services/api'
import type { ShowNotice } from './useNotice'

const MUTATION_KEY = ['routines']

/** The routines, already showing changes that the hub is still saving. */
export function useRoutineEdits(saved: Routines | null, showNotice: ShowNotice) {
  const queryClient = useQueryClient()
  const [edits, setEdits] = useState<Partial<Routines>>({})
  const [lastSaved, setLastSaved] = useState(saved)
  const isSaving = useIsMutating({ mutationKey: MUTATION_KEY }) > 0

  // The hub has reported its lists, so they take over again
  if (saved !== lastSaved) {
    setLastSaved(saved)
    if (!isSaving) setEdits({})
  }

  const { mutate, reset, error, data } = useMutation({
    mutationKey: MUTATION_KEY,
    mutationFn: setRoutine,
    // One at a time, or an older change could arrive last and win
    scope: { id: MUTATION_KEY[0] },
    onSuccess: ({ warnings }) => warnings.forEach((warning) => showNotice(warning, true)),
    onError: (error) => showNotice(error.message, true),
    // The hub's report of the change may still be on its way, so go by the reply until then
    onSettled: (reply) => {
      const isLast = queryClient.isMutating({ mutationKey: MUTATION_KEY }) === 1
      if (isLast) setEdits(reply?.routines ?? {})
    },
  })

  return {
    routines: saved && { ...saved, ...edits },
    saveRoutine: (id: RoutineId, items: string[]) => {
      setEdits((current) => ({ ...current, [id]: items }))
      mutate({ id, items })
    },
    problems: [error, ...(data?.warnings ?? []).map((warning) => new Error(warning))],
    forgetProblems: reset,
  }
}

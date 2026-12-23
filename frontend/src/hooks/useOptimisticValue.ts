import { useEffect, useState } from 'react'

const OPTIMISTIC_MS = 3000

/** Shows a value the user just chose until the server has had time to catch up. */
export function useOptimisticValue<T>(serverValue: T): [T, (value: T) => void] {
  const [pending, setPending] = useState<{ value: T } | null>(null)

  useEffect(() => {
    if (!pending) return
    const timeout = setTimeout(() => setPending(null), OPTIMISTIC_MS)
    return () => clearTimeout(timeout)
  }, [pending])

  return [pending ? pending.value : serverValue, (value) => setPending({ value })]
}

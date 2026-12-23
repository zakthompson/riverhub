import { useEffect, useState } from 'react'

const NOTICE_MS = 5000

interface Notice {
  text: string
  isError: boolean
}

export type ShowNotice = (text: string, isError?: boolean) => void

/** A short message about what just happened, which goes away by itself. */
export function useNotice(): [Notice | null, ShowNotice] {
  const [notice, setNotice] = useState<Notice | null>(null)

  useEffect(() => {
    if (!notice) return
    const timeout = setTimeout(() => setNotice(null), NOTICE_MS)
    return () => clearTimeout(timeout)
  }, [notice])

  return [notice, (text, isError = false) => setNotice({ text, isError })]
}

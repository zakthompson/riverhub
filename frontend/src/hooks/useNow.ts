import { useEffect, useState } from 'react'

const TICK_MS = 1000
const DAY_STARTS_HOUR = 6
const NIGHT_STARTS_HOUR = 18

export function useNow() {
  const [now, setNow] = useState(() => new Date())

  useEffect(() => {
    const timer = setInterval(() => setNow(new Date()), TICK_MS)
    return () => clearInterval(timer)
  }, [])

  return now
}

export const isDaytime = (time: Date) =>
  time.getHours() >= DAY_STARTS_HOUR && time.getHours() < NIGHT_STARTS_HOUR

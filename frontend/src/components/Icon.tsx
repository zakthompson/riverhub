const FILLED = {
  play: 'M8 5v14l11-7z',
  pause: 'M6 4h4v16H6V4zm8 0h4v16h-4V4z',
  stop: 'M6 6h12v12H6z',
  previous: 'M6 6h2v12H6zm3.5 6l8.5 6V6z',
  next: 'M6 18l8.5-6L6 6v12zM16 6v12h2V6h-2z',
  minus: 'M19 13H5v-2h14v2z',
  plus: 'M19 13h-6v6h-2v-6H5v-2h6V5h2v6h6v2z',
  volume: 'M3 9v6h4l5 5V4L7 9H3zm13.5 3c0-1.77-1.02-3.29-2.5-4.03v8.05c1.48-.73 2.5-2.25 2.5-4.02z',
}

const OUTLINED = {
  close: 'M6 18L18 6M6 6l12 12',
  music:
    'M9 19V6l12-3v13M9 19c0 1.105-1.343 2-3 2s-3-.895-3-2 1.343-2 3-2 3 .895 3 2zm12-3c0 1.105-1.343 2-3 2s-3-.895-3-2 1.343-2 3-2 3 .895 3 2zM9 10l12-3',
  settings: 'M4 7h10M18 7h2M4 17h2M10 17h10M16 5v4M8 15v4',
  speakerOff: 'M11 5L6 9H3v6h3l5 4V5zM16 9a4 4 0 010 6M4 3l17 18',
}

type IconName = keyof typeof FILLED | keyof typeof OUTLINED

interface IconProps {
  name: IconName
  className: string
  strokeWidth?: number
}

export function Icon({ name, className, strokeWidth = 2 }: IconProps) {
  if (name in FILLED) {
    return (
      <svg className={className} fill="currentColor" viewBox="0 0 24 24" aria-hidden="true">
        <path d={FILLED[name as keyof typeof FILLED]} />
      </svg>
    )
  }
  return (
    <svg
      className={className}
      fill="none"
      stroke="currentColor"
      viewBox="0 0 24 24"
      aria-hidden="true"
    >
      <path
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth={strokeWidth}
        d={OUTLINED[name as keyof typeof OUTLINED]}
      />
    </svg>
  )
}

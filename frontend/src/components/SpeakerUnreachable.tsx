/** Unobtrusive corner icon: a speaker with a slash through it. */
export function SpeakerUnreachable() {
  return (
    <div
      role="status"
      aria-label="Speaker unreachable"
      className="fixed right-6 bottom-6 animate-pulse text-gray-400"
    >
      <svg className="h-10 w-10" fill="none" stroke="currentColor" viewBox="0 0 24 24">
        <path
          strokeLinecap="round"
          strokeLinejoin="round"
          strokeWidth={1.5}
          d="M11 5L6 9H3v6h3l5 4V5zM16 9a4 4 0 010 6M4 3l17 18"
        />
      </svg>
    </div>
  )
}

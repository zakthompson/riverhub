/** Disappears by itself, because the hub says when the speaker has stopped after all. */
export function StopWarning() {
  return (
    <p role="alert" className="text-amber-300">
      The speaker couldn't be stopped. It will be as soon as it's back.
    </p>
  )
}

export function ErrorText({ error }: { error: Error | null }) {
  return (
    error && (
      <p role="alert" className="text-sm text-red-400">
        {error.message}
      </p>
    )
  )
}

/** Shows every distinct error, so that an old one can't hide a newer one. */
export function ErrorText({ errors }: { errors: (Error | null)[] }) {
  const messages = new Set(errors.flatMap((error) => (error ? [error.message] : [])))

  return [...messages].map((message) => (
    <p key={message} role="alert" className="text-sm text-red-400">
      {message}
    </p>
  ))
}

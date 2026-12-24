/** What a switch looks like. The button around it does the switching. */
export function SwitchTrack({ isOn }: { isOn: boolean }) {
  return (
    <span
      className={`flex h-8 w-14 flex-none rounded-full p-1 transition-colors ${isOn ? 'bg-pink-600' : 'bg-slate-600'}`}
    >
      <span
        className={`h-6 w-6 rounded-full bg-white transition-transform ${isOn ? 'translate-x-6' : ''}`}
      />
    </span>
  )
}

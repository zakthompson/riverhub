import { AppPreview } from './AppPreview'
import { CardList } from './CardList'
import { Features } from './Features'
import { SpeakerPicker } from './SpeakerPicker'
import { TapStatus } from './TapStatus'

export function DevPage() {
  return (
    <div className="flex h-screen flex-col bg-slate-950 text-slate-100 lg:flex-row">
      <main className="flex min-h-0 min-w-0 flex-1 flex-col gap-4 p-6">
        <AppPreview />
        <TapStatus />
      </main>
      <aside className="flex min-h-0 flex-1 flex-col gap-6 bg-slate-800 p-6 lg:w-96 lg:flex-none">
        <SpeakerPicker />
        <Features />
        <CardList />
      </aside>
    </div>
  )
}

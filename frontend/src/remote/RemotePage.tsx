import { useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { Icon } from '../components/Icon'
import { useHubMessages } from '../hooks/useHubMessages'
import { useHubState } from '../hooks/useHubState'
import type { RoutineId } from '../routines/items'
import { selectSpeaker, setFeature, type Card } from '../services/api'
import { AddCard } from './AddCard'
import { CardList } from './CardList'
import { EditCard } from './EditCard'
import { EditRoutine } from './EditRoutine'
import { NowPlaying } from './NowPlaying'
import { RoutineList } from './RoutineList'
import { StopWarning } from './StopWarning'
import { Settings } from './Settings'
import { useNotice } from './useNotice'
import { useRoutineEdits } from './useRoutineEdits'

type OpenSheet =
  | { name: 'settings' }
  | { name: 'add' }
  | { name: 'edit'; card: Card }
  | { name: 'routine'; id: RoutineId }

export function RemotePage() {
  const { speaker, features, routines: savedRoutines, isStopPending } = useHubState()
  const [sheet, setSheet] = useState<OpenSheet | null>(null)
  const [newCardId, setNewCardId] = useState<string | null>(null)
  const [notice, showNotice] = useNotice()
  // These live here so that their outcome still shows up if Settings is closed meanwhile
  const noticeProblems = {
    onSuccess: ({ warnings }: { warnings: string[] }) =>
      warnings.forEach((warning) => showNotice(warning, true)),
    onError: (error: Error) => showNotice(error.message, true),
  }
  const switchFeature = useMutation({ mutationFn: setFeature, ...noticeProblems })
  const switchSpeaker = useMutation({ mutationFn: selectSpeaker, ...noticeProblems })

  const { routines, saveRoutine, problems, forgetProblems } = useRoutineEdits(
    savedRoutines,
    showNotice
  )

  const isAdding = sheet?.name === 'add'

  useHubMessages((message) => {
    if (message.type === 'card_read' && message.error) {
      // Don't swap the card under a form that is being filled in
      if (!isAdding || !newCardId) setNewCardId(message.cardId)
    } else if (message.type === 'error' && message.source === 'system') {
      showNotice(message.message, true)
    }
  })

  const closeSheet = () => setSheet(null)
  const finishAdding = () => {
    closeSheet()
    setNewCardId(null)
  }

  return (
    <main className="mx-auto flex min-h-dvh max-w-lg flex-col gap-6 p-4 pb-24">
      <header className="flex items-center justify-between">
        <div className="min-w-0">
          <h1 className="text-2xl font-bold">RiverHub</h1>
          {speaker && (
            <p className="flex items-center gap-1 text-sm text-slate-400">
              <Icon name="volume" className="h-4 w-4 flex-none" />
              <span className="sr-only">Speaker:</span>
              <span className="truncate">{speaker.speakerName}</span>
            </p>
          )}
        </div>
        <button
          className="flex h-11 w-11 items-center justify-center rounded-full bg-slate-800"
          onClick={() => {
            if (!switchFeature.isPending) switchFeature.reset()
            if (!switchSpeaker.isPending) switchSpeaker.reset()
            setSheet({ name: 'settings' })
          }}
          aria-label="Settings"
        >
          <Icon name="settings" className="h-6 w-6" />
        </button>
      </header>

      <NowPlaying speaker={speaker} features={features} />
      {isStopPending && <StopWarning />}

      {newCardId && !isAdding && (
        <div role="alert" className="flex items-center gap-2 rounded-2xl bg-blue-900 p-3">
          <p className="flex-1">A new card was tapped on the hub</p>
          <button className="button button-primary" onClick={() => setSheet({ name: 'add' })}>
            Set up
          </button>
          <button className="button" onClick={() => setNewCardId(null)}>
            Ignore
          </button>
        </div>
      )}

      {routines && (
        <RoutineList
          routines={routines}
          features={features}
          onEdit={(id) => {
            forgetProblems()
            setSheet({ name: 'routine', id })
          }}
        />
      )}

      <CardList
        features={features}
        onAdd={() => setSheet({ name: 'add' })}
        onEdit={(card) => setSheet({ name: 'edit', card })}
        showNotice={showNotice}
      />

      {notice && (
        <p
          role="status"
          className={`fixed inset-x-4 bottom-4 mx-auto max-w-lg rounded-xl p-4 shadow-2xl ${notice.isError ? 'bg-red-800' : 'bg-slate-700'}`}
        >
          {notice.text}
        </p>
      )}

      {sheet?.name === 'settings' && (
        <Settings
          features={features}
          isSwitching={switchFeature.isPending}
          onSwitch={switchFeature.mutate}
          speakerName={speaker?.speakerName ?? null}
          switchingTo={switchSpeaker.isPending ? switchSpeaker.variables : null}
          onSelectSpeaker={switchSpeaker.mutate}
          onClose={closeSheet}
          isStopPending={isStopPending}
          errors={[switchFeature, switchSpeaker].flatMap(({ error, data }) => [
            error,
            ...(data?.warnings ?? []).map((warning) => new Error(warning)),
          ])}
        />
      )}
      {sheet?.name === 'routine' && (
        <EditRoutine
          id={sheet.id}
          itemIds={routines && routines[sheet.id]}
          onSave={(items) => saveRoutine(sheet.id, items)}
          onClose={closeSheet}
          errors={problems}
        />
      )}
      {isAdding && <AddCard cardId={newCardId} onClose={finishAdding} />}
      {sheet?.name === 'edit' && <EditCard card={sheet.card} onClose={closeSheet} />}
    </main>
  )
}

import { ErrorText } from '../components/ErrorText'
import { Icon } from '../components/Icon'
import { SwitchTrack } from '../components/SwitchTrack'
import {
  findItems,
  ITEMS,
  ROUTINE_NAMES,
  type RoutineId,
  type RoutineItem,
} from '../routines/items'
import { Sheet } from './Sheet'
import { useDragOrder } from './useDragOrder'

interface ItemSwitchProps {
  item: RoutineItem
  isOn: boolean
  onSwitch: () => void
}

function ItemSwitch({ item, isOn, onSwitch }: ItemSwitchProps) {
  return (
    <button
      role="switch"
      aria-checked={isOn}
      aria-label={item.name}
      className="flex min-w-0 flex-1 items-center gap-3 py-2 text-left"
      onClick={onSwitch}
    >
      <span
        className={`flex h-11 w-11 flex-none items-center justify-center rounded-xl bg-[#fffdf5] ${isOn ? '' : 'opacity-50'}`}
      >
        <img src={item.image} alt="" className="h-9 w-9" />
      </span>
      <span className={`flex-1 truncate font-medium ${isOn ? '' : 'text-slate-400'}`}>
        {item.name}
      </span>
      <SwitchTrack isOn={isOn} />
    </button>
  )
}

interface ItemListProps {
  itemIds: string[]
  onSave: (itemIds: string[]) => void
}

function ItemList({ itemIds, onSave }: ItemListProps) {
  const chosen = findItems(itemIds)
  const chosenIds = chosen.map((item) => item.id)
  const others = ITEMS.filter((item) => !chosen.includes(item))
  const { draggedIndex, handleProps, rowStyle } = useDragOrder(chosenIds, onSave)

  return (
    <>
      <section className="flex flex-col gap-2">
        <p className="text-sm text-slate-400">
          {chosen.length > 0
            ? 'Drag to change the order'
            : 'Nothing yet. Switch on what River should do.'}
        </p>
        <ul className="flex flex-col gap-(--row-gap) [--row-gap:0.5rem]">
          {chosen.map((item, index) => (
            <li
              key={item.id}
              className={`flex items-center rounded-2xl pr-3 select-none ${index === draggedIndex ? 'bg-slate-700 shadow-2xl' : 'bg-slate-900'} ${draggedIndex !== null && index !== draggedIndex ? 'transition-transform' : ''}`}
              style={rowStyle(index)}
            >
              <span
                className="flex h-15 w-11 flex-none cursor-grab touch-none items-center justify-center text-slate-500"
                {...handleProps(index)}
              >
                <Icon name="drag" className="h-6 w-6" />
              </span>
              <ItemSwitch
                item={item}
                isOn
                onSwitch={() => onSave(chosenIds.filter((chosenId) => chosenId !== item.id))}
              />
            </li>
          ))}
        </ul>
      </section>
      {others.length > 0 && (
        <section className="flex flex-col gap-2">
          <h3 className="text-sm text-slate-400">Not in this routine</h3>
          <ul className="flex flex-col gap-2">
            {others.map((item) => (
              <li key={item.id} className="flex px-3">
                <ItemSwitch
                  item={item}
                  isOn={false}
                  onSwitch={() => onSave([...chosenIds, item.id])}
                />
              </li>
            ))}
          </ul>
        </section>
      )}
    </>
  )
}

interface EditRoutineProps {
  id: RoutineId
  /** null while the hub can't be reached */
  itemIds: string[] | null
  onSave: (itemIds: string[]) => void
  onClose: () => void
  errors: (Error | null)[]
}

export function EditRoutine({ id, itemIds, onSave, onClose, errors }: EditRoutineProps) {
  return (
    <Sheet title={ROUTINE_NAMES[id]} onClose={onClose}>
      {/* Stays in sight, as the list is longer than the screen */}
      <div className="sticky top-0 z-10 bg-slate-950 empty:hidden">
        <ErrorText errors={errors} />
      </div>
      {itemIds ? (
        <ItemList itemIds={itemIds} onSave={onSave} />
      ) : (
        <p role="status">Connecting to the hub…</p>
      )}
    </Sheet>
  )
}

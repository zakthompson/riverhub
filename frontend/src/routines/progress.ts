/** How far along a routine is. Its cards are known only by their position. */
export interface Progress {
  checked: boolean[]
  current: number
}

export const startProgress = (count: number): Progress => ({
  checked: Array<boolean>(count).fill(false),
  current: 0,
})

export const toggleCurrent = ({ checked, current }: Progress): Progress => ({
  checked: checked.map((isChecked, index) => (index === current ? !isChecked : isChecked)),
  current,
})

export const goTo = (progress: Progress, index: number): Progress =>
  index in progress.checked ? { ...progress, current: index } : progress

/** The closest other unchecked card, looking forward and then round from the start */
const findNextUnchecked = ({ checked, current }: Progress) =>
  checked
    .map((_, step) => (current + step) % checked.length)
    .slice(1)
    .find((index) => !checked[index])

export const goToNextUnchecked = (progress: Progress): Progress =>
  goTo(progress, findNextUnchecked(progress) ?? progress.current)

export const canSkip = (progress: Progress) => findNextUnchecked(progress) !== undefined

export const isFinished = ({ checked }: Progress) => checked.every(Boolean)

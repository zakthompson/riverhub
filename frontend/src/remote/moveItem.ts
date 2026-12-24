export const moveItem = <T>(items: T[], from: number, to: number): T[] => {
  const others = items.filter((_, index) => index !== from)
  return [...others.slice(0, to), items[from], ...others.slice(to)]
}

// Wysokość (w minutach) pozycji przypiętej do krawędzi siatki.
export const PINNED_MINUTES = 30

// Układ pozycji w jednym dniu. `top`/`height` w minutach od `startHour`.
// Pozycje zaczynające się tego dnia, ale leżące w całości przed `startHour` albo
// po `endHour`, są przypinane do górnej/dolnej krawędzi siatki (z `clippedStart`
// albo `clippedEnd`), żeby dało się je zobaczyć i otworzyć. Pozycje z innych dni
// spoza siatki są pomijane.
export function layoutDay(items, day, { startHour = 7, endHour = 21 } = {}) {
  const at = (hour, dayOffset = 0) =>
    new Date(day.getFullYear(), day.getMonth(), day.getDate() + dayOffset, hour)
  const dayStart = at(0)
  const dayEnd = at(0, 1)
  const windowStart = at(startHour)
  const windowEnd = at(endHour)
  const pinnedTopEnd = new Date(windowStart.getTime() + PINNED_MINUTES * 60000)
  const pinnedBottomStart = new Date(windowEnd.getTime() - PINNED_MINUTES * 60000)
  const minutes = (from, to) => Math.round((to - from) / 60000)

  // Zakres rysowania pozycji albo `null`, gdy pozycji nie ma w tym dniu.
  const displayRange = (item) => {
    if (item.start < windowEnd && item.end > windowStart) {
      return [
        item.start < windowStart ? windowStart : item.start,
        item.end > windowEnd ? windowEnd : item.end,
      ]
    }
    if (item.start < dayStart || item.start >= dayEnd) return null
    return item.end <= windowStart ? [windowStart, pinnedTopEnd] : [pinnedBottomStart, windowEnd]
  }

  const visible = items
    .flatMap((item) => {
      const range = displayRange(item)
      if (range === null) return []
      const [start, end] = range
      return [
        {
          item,
          start,
          end,
          top: minutes(windowStart, start),
          height: minutes(start, end),
          clippedStart: item.start < windowStart,
          clippedEnd: item.end > windowEnd,
        },
      ]
    })
    .sort((a, b) => a.start - b.start || b.end - a.end)

  // Grupy połączonych nakładaniem pozycji; w grupie kolumny przydzielane zachłannie.
  const result = []
  let group = []
  let groupEnd = null
  const flush = () => {
    const columnEnds = []
    for (const entry of group) {
      let column = columnEnds.findIndex((end) => end <= entry.start)
      if (column === -1) column = columnEnds.length
      columnEnds[column] = entry.end
      entry.column = column
    }
    for (const entry of group) {
      const { start: _s, end: _e, ...rest } = entry
      result.push({ ...rest, columns: columnEnds.length })
    }
    group = []
    groupEnd = null
  }
  for (const entry of visible) {
    if (groupEnd !== null && entry.start >= groupEnd) flush()
    group.push(entry)
    if (groupEnd === null || entry.end > groupEnd) groupEnd = entry.end
  }
  flush()
  return result
}

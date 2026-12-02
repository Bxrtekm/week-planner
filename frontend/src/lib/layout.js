// Układ pozycji w jednym dniu. `top`/`height` w minutach od `startHour`.
export function layoutDay(items, day, { startHour = 7, endHour = 21 } = {}) {
  const windowStart = new Date(day.getFullYear(), day.getMonth(), day.getDate(), startHour)
  const windowEnd = new Date(day.getFullYear(), day.getMonth(), day.getDate(), endHour)
  const minutes = (from, to) => Math.round((to - from) / 60000)

  const visible = items
    .filter((item) => item.start < windowEnd && item.end > windowStart)
    .map((item) => {
      const start = item.start < windowStart ? windowStart : item.start
      const end = item.end > windowEnd ? windowEnd : item.end
      return {
        item,
        start,
        end,
        top: minutes(windowStart, start),
        height: minutes(start, end),
        clippedStart: item.start < windowStart,
        clippedEnd: item.end > windowEnd,
      }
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

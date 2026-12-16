// Model czasem pogrubia fragmenty odpowiedzi (`**tekst**`).
// Dzieli tekst na części; gwiazdki bez pary zostają bez zmian.
export function boldParts(text) {
  return text
    .split(/\*\*(\S(?:.*?\S)?)\*\*/)
    .map((part, index) => ({ text: part, bold: index % 2 === 1 }))
    .filter((part) => part.text !== '')
}

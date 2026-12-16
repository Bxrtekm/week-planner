// Model czasem pogrubia fragmenty odpowiedzi (`**tekst**`).
// Dzieli tekst na części; gwiazdki bez pary i potęgowanie (`x**2`) zostają bez zmian.
export function boldParts(text) {
  return text
    .split(/(?<![\p{L}\p{N}*])\*\*(\S(?:.*?\S)?)\*\*/u)
    .map((part, index) => ({ text: part, bold: index % 2 === 1 }))
    .filter((part) => part.text !== '')
}

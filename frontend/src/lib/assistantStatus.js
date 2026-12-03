// Tekst stanu asystenta w Ustawieniach (`GET /api/assistant`).
export function assistantStatusText({ configured, model }) {
  return configured
    ? `Klucz Gemini skonfigurowany ✓ · model ${model}`
    : 'Brak klucza Gemini — asystent jest wyłączony.'
}

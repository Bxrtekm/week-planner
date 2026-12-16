import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './styles.css'
import App from './App.jsx'
import { apiGet } from './lib/api.js'
import { loadTheme, pageTheme } from './lib/theme.js'

loadTheme(() => apiGet('/preferences/theme'), pageTheme().apply).then(() => {
  createRoot(document.getElementById('root')).render(
    <StrictMode>
      <App />
    </StrictMode>,
  )
})

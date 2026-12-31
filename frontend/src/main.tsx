import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import App from './App.tsx'
import './neon.css'
import CricketBackground from './CricketBackground.tsx'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <CricketBackground />
    <App />
  </StrictMode>,
)
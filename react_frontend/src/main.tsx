import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './styles/global.css'
import CaptchaPage from './captcha_page.tsx'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <CaptchaPage />
  </StrictMode>,
)

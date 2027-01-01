import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { ClerkProvider } from '@clerk/react'
import '@fontsource-variable/roboto'
import './index.css'
import App from './App.jsx'

const key = import.meta.env.VITE_CLERK_PUBLISHABLE_KEY

// Clerk's sign-in screens in the same black and white
const appearance = {
  variables: {
    colorPrimary: '#ffffff',
    colorPrimaryForeground: '#000000',
    colorBackground: '#0d0d0d',
    colorForeground: '#ffffff',
    colorMutedForeground: '#8c8c8c',
    colorNeutral: '#ffffff',
    colorInput: '#1a1a1a',
    colorInputForeground: '#ffffff',
    borderRadius: '12px',
  },
}

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <ClerkProvider publishableKey={key} appearance={appearance} afterSignOutUrl="/">
      <App />
    </ClerkProvider>
  </StrictMode>,
)

import { useAuth } from '@clerk/react'
import Dashboard from './Dashboard.jsx'
import Landing from './Landing.jsx'

export default function App() {
  const { isLoaded, isSignedIn, userId } = useAuth()
  if (!isLoaded) return <div className="progress" />
  // keyed by user so nothing from one account stays on screen for another
  return isSignedIn ? <Dashboard key={userId} /> : <Landing />
}

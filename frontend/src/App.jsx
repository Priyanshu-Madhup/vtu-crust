import { useEffect, useState } from 'react'
import { useAuth } from '@clerk/react'
import Dashboard from './Dashboard.jsx'
import Landing from './Landing.jsx'

export default function App() {
  const { isLoaded, isSignedIn, userId } = useAuth()
  // "#home" is the landing page for someone already signed in
  const [hash, setHash] = useState(window.location.hash)
  useEffect(() => {
    const read = () => {
      setHash(window.location.hash)
      window.scrollTo(0, 0)
    }
    window.addEventListener('hashchange', read)
    return () => window.removeEventListener('hashchange', read)
  }, [])
  if (!isLoaded) return <div className="progress" />
  // keyed by user so nothing from one account stays on screen for another
  return isSignedIn && hash !== '#home' ? <Dashboard key={userId} /> : <Landing signedIn={isSignedIn} />
}

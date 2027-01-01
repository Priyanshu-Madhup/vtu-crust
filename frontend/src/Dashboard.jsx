import { useCallback, useEffect, useState } from 'react'
import { useAuth, UserButton } from '@clerk/react'
import Download from './Download.jsx'
import Dropdown from './Dropdown.jsx'
import FetchResults from './FetchResults.jsx'
import Greeting from './Greeting.jsx'
import Overview from './Overview.jsx'
import Profile from './Profile.jsx'
import SemesterCard, { Confirm, FilePicker } from './Semester.jsx'
import { downloadCard } from './card.js'

const API = import.meta.env.VITE_API_URL || 'http://localhost:8000'

export default function Dashboard() {
  const { getToken } = useAuth()
  const [result, setResult] = useState(null)
  const [branches, setBranches] = useState([])
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [over, setOver] = useState(false)
  // semesters ticked for the card; null while the panel is closed
  const [picked, setPicked] = useState(null)
  const [fetching, setFetching] = useState(false)
  // in the address, so the browser's back button leaves the profile
  const [hash, setHash] = useState(window.location.hash)
  const onProfile = hash === '#profile'

  useEffect(() => {
    const read = () => setHash(window.location.hash)
    window.addEventListener('hashchange', read)
    return () => window.removeEventListener('hashchange', read)
  }, [])

  const request = useCallback(
    async (path, { method = 'GET', body } = {}) => {
      const headers = { Authorization: `Bearer ${await getToken()}` }
      const json = body && !(body instanceof FormData)
      if (json) headers['Content-Type'] = 'application/json'
      let response
      try {
        response = await fetch(`${API}${path}`, { method, headers, body: json ? JSON.stringify(body) : body })
      } catch {
        throw new Error('Could not reach the server. Check your connection and try again.')
      }
      const data = await response.json().catch(() => null)
      if (!response.ok) {
        throw new Error(typeof data?.detail === 'string' ? data.detail : 'Something went wrong. Try again.')
      }
      return data
    },
    [getToken],
  )

  // every change returns the recalculated results; resolves to whether it worked
  async function send(path, options) {
    setBusy(true)
    setError('')
    try {
      setResult(await request(path, options))
      return true
    } catch (e) {
      setError(e.message)
      return false
    } finally {
      setBusy(false)
    }
  }

  const load = useCallback(() => {
    request('/api/me')
      .then(setResult)
      .catch((e) => setError(e.message))
  }, [request])

  useEffect(() => load(), [load])

  // only needed when the sheet has no USN we can read the branch from
  const needsBranch = result?.semesters.length > 0 && !result.student?.branch
  useEffect(() => {
    if (!needsBranch) return
    fetch(`${API}/api/branches`)
      .then((r) => r.json())
      .then(setBranches)
      .catch(() => setBranches([]))
  }, [needsBranch])

  function upload(files) {
    if (!files.length || busy) return
    const body = new FormData()
    files.forEach((file) => body.append('files', file))
    send('/api/results', { method: 'POST', body })
  }

  const empty = result !== null && result.semesters.length === 0

  return (
    <div
      className={`page${over ? ' over' : ''}`}
      onDragOver={(e) => {
        e.preventDefault()
        if (!onProfile) setOver(true)
      }}
      onDragLeave={(e) => {
        if (!e.currentTarget.contains(e.relatedTarget)) setOver(false)
      }}
      onDrop={(e) => {
        e.preventDefault()
        setOver(false)
        if (!onProfile) upload([...e.dataTransfer.files])
      }}
    >
      <header className="wrap top">
        <div>
          {/* the brand stands alone over the results */}
          <a className={onProfile ? 'label mark' : 'brand'} href="#home" title="Home page">
            <img src="/logo.png" alt="" />
            VTU Crust
          </a>
          {onProfile && <h1>Profile</h1>}
        </div>
        <div className="account">
          <a className="chip" href={onProfile ? '#' : '#profile'}>
            {onProfile ? 'Back to results' : 'My profile'}
          </a>
          <UserButton />
        </div>
      </header>

      {onProfile ? (
        <Profile request={request} onSaved={load} />
      ) : (
      <main className="wrap">
        {result === null && !error && <div className="progress" />}

        {empty && (
          <section className="card hero welcome">
            <h2>Add your first result</h2>
            <p className="soft">
              Upload one semester or all of them. Subjects and credits are picked up for you.
            </p>
            <FilePicker className="btn" onFiles={upload} busy={busy}>
              {busy ? 'Reading your results' : 'Choose files'}
            </FilePicker>
            <p className="soft">Or drag them anywhere on this page. PDF, JPG, PNG or WebP, up to 20 MB each.</p>
            <button type="button" className="chip" aria-expanded={fetching} onClick={() => setFetching(!fetching)}>
              Fetch my results from VTU
            </button>
          </section>
        )}

        {result && !empty && <Greeting result={result} />}
        {result && !empty && <Overview result={result} />}

        <div className="status" aria-live="polite">
          {busy && <div className="progress" />}
          {error && (
            <p className="note error" role="alert">
              {error}
            </p>
          )}
        </div>

        {result && !empty && (
          <div className="toolbar">
            <FilePicker className="btn" onFiles={upload} busy={busy}>
              {busy ? 'Working' : 'Add results'}
            </FilePicker>
            <button type="button" className="chip" aria-expanded={picked !== null}
              onClick={() => setPicked(picked ? null : result.semesters.map((s) => s.semester))}>
              Download card
            </button>
            <Confirm
              className="chip"
              busy={busy}
              ask="Press again to delete everything"
              onConfirm={() => send('/api/me', { method: 'DELETE' })}
            >
              Delete my data
            </Confirm>
            <button type="button" className={`chip${fetching ? ' on' : ''}`} aria-expanded={fetching}
              onClick={() => setFetching(!fetching)}>
              Fetch my results
            </button>
          </div>
        )}

        {result && fetching && <FetchResults student={result.student} busy={busy} onFiles={upload} />}

        {result && !empty && picked && (
          <Download
            semesters={result.semesters}
            picked={picked}
            onPick={setPicked}
            getToken={getToken}
          />
        )}

        {needsBranch && branches.length > 0 && (
          <label className="branch">
            Your branch
            <Dropdown
              searchable
              value={result.branch ?? ''}
              disabled={busy}
              options={[['', 'Not selected'], ...branches.map((name) => [name, name])]}
              onChange={(branch) => send('/api/branch', { method: 'PUT', body: { branch } })}
            />
          </label>
        )}

        {result?.warnings.length > 0 && (
          <div className="note">
            <b>Check these before you trust the total</b>
            <ul>
              {result.warnings.map((warning) => (
                <li key={warning}>{warning}</li>
              ))}
            </ul>
          </div>
        )}

        {result && !empty && (
          <div className="semesters">
            {result.semesters.map((semester) => (
              <SemesterCard
                key={semester.semester}
                semester={semester}
                busy={busy}
                onFiles={upload}
                onEdit={(code, marks) => send(`/api/courses/${code}`, { method: 'PUT', body: marks })}
                onRestore={(code) => send(`/api/courses/${code}/edit`, { method: 'DELETE' })}
                onRemove={() => send(`/api/semesters/${semester.semester}`, { method: 'DELETE' })}
                onDownload={() => downloadCard(getToken, [semester.semester]).catch((e) => setError(e.message))}
              />
            ))}
          </div>
        )}
      </main>
      )}

      <footer className="wrap soft">
        <p>
          Your marks and profile are saved to your account. Result files are not kept. Photos and scans are sent
          to an outside service to be read, including the name and USN on them.
        </p>
        <p>An unofficial student tool, not affiliated with VTU. Your official grade card is the final word.</p>
      </footer>
    </div>
  )
}

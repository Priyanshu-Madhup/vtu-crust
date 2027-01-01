import { useCallback, useEffect, useState } from 'react'
import { useAuth, UserButton } from '@clerk/react'
import Overview from './Overview.jsx'
import SemesterCard, { Confirm, FilePicker } from './Semester.jsx'

const API = import.meta.env.VITE_API_URL || 'http://localhost:8000'

export default function Dashboard() {
  const { getToken } = useAuth()
  const [result, setResult] = useState(null)
  const [branches, setBranches] = useState([])
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [over, setOver] = useState(false)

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

  useEffect(() => {
    request('/api/me')
      .then(setResult)
      .catch((e) => setError(e.message))
  }, [request])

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
        setOver(true)
      }}
      onDragLeave={(e) => {
        if (!e.currentTarget.contains(e.relatedTarget)) setOver(false)
      }}
      onDrop={(e) => {
        e.preventDefault()
        setOver(false)
        upload([...e.dataTransfer.files])
      }}
    >
      <header className="wrap top">
        <div>
          <p className="label">VTU Crust</p>
          <h1>Overview</h1>
        </div>
        <div className="account">
          <span className="pill">2022 scheme</span>
          <UserButton />
        </div>
      </header>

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
            <p className="soft">Or drag them anywhere on this page. PDF, JPG, PNG or WebP, up to 10 MB each.</p>
          </section>
        )}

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
            <Confirm
              className="chip"
              busy={busy}
              ask="Press again to delete everything"
              onConfirm={() => send('/api/me', { method: 'DELETE' })}
            >
              Delete my data
            </Confirm>
          </div>
        )}

        {needsBranch && branches.length > 0 && (
          <label className="branch">
            Your branch
            <select
              value={result.branch ?? ''}
              disabled={busy}
              onChange={(e) => send('/api/branch', { method: 'PUT', body: { branch: e.target.value } })}
            >
              <option value="">Not selected</option>
              {branches.map((name) => (
                <option key={name}>{name}</option>
              ))}
            </select>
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
              />
            ))}
          </div>
        )}
      </main>

      <footer className="wrap soft">
        <p>
          Your marks and USN are saved to your account. Files are not kept. Photos and scans are sent
          to an AI service (OpenRouter) to be read, including the name and USN on them.
        </p>
        <p>An unofficial student tool, not affiliated with VTU. Your official grade card is the final word.</p>
      </footer>
    </div>
  )
}

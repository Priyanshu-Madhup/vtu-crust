import { useState } from 'react'
import Dropdown from './Dropdown.jsx'
import { FilePicker } from './Semester.jsx'
import { SESSIONS, sessionKey } from './resultLinks.js'

const HOME = 'https://results.vtu.ac.in/'

// VTU's site refuses to be shown inside another page, so it opens in a small window over this one
function openWindow(url) {
  const width = Math.min(960, window.screen.availWidth)
  const height = Math.min(820, window.screen.availHeight)
  const left = window.screenX + Math.max(0, (window.outerWidth - width) / 2)
  const opened = window.open('', 'vtu-results', `popup,width=${width},height=${height},left=${left},top=60`)
  if (!opened) return false
  opened.opener = null
  opened.location.replace(url)
  return true
}

export default function FetchResults({ student, busy, onFiles }) {
  const [semester, setSemester] = useState(null)
  const [key, setKey] = useState('')
  const [blocked, setBlocked] = useState(false)
  const [copied, setCopied] = useState(false)
  // lateral entrants sit the exams of the batch one year ahead
  const batch = student && student.year - (student.lateral_entry ? 1 : 0)
  const session = SESSIONS.find((s) => s.key === key)

  function choose(number) {
    setSemester(number)
    setKey(batch ? sessionKey(batch, number) : '')
  }

  const open = (url) => setBlocked(!openWindow(url))

  return (
    <section className="card download" aria-label="Fetch my results">
      <h2>Which semester do you need?</h2>
      <div className="actions">
        {[1, 2, 3, 4, 5, 6, 7, 8].map((number) => (
          <button type="button" key={number} className={`chip${semester === number ? ' on' : ''}`}
            aria-pressed={semester === number} onClick={() => choose(number)}>
            Semester {number}
          </button>
        ))}
      </div>

      {semester && (
        <>
          <label className="season">
            Exam season {batch ? '(change it for a backlog or makeup)' : '(when you wrote the exam)'}
            <Dropdown
              value={session ? key : ''}
              options={[['', batch ? 'Not listed here yet' : 'Select'], ...SESSIONS.map((s) => [s.key, s.label])]}
              onChange={setKey}
            />
          </label>

          <div className="actions">
            <button type="button" className="btn" onClick={() => open(session?.url ?? HOME)}>
              {session ? 'Open VTU result' : 'Open all VTU results'}
            </button>
            {session?.reval && (
              <button type="button" className="btn ghost" onClick={() => open(session.reval)}>
                Open revaluation result
              </button>
            )}
            {student && (
              <button type="button" className="chip" onClick={() => {
                navigator.clipboard.writeText(student.usn).then(() => setCopied(true))
              }}>
                {copied ? 'USN copied' : `Copy ${student.usn}`}
              </button>
            )}
          </div>

          <ol className="howto soft">
            <li>In the VTU window, enter your USN and the captcha.</li>
            <li>Press Ctrl + P and choose “Save as PDF”.</li>
            <li>Close that window and upload the PDF here.</li>
          </ol>
          <FilePicker className="btn ghost" onFiles={onFiles} busy={busy}>
            {busy ? 'Working' : 'Upload the saved PDF'}
          </FilePicker>
          {blocked && (
            <p className="note" role="alert">
              Your browser blocked the window. Allow pop-ups for this site and try again.
            </p>
          )}
        </>
      )}
    </section>
  )
}

import { useState } from 'react'
import { downloadCard } from './card.js'
import { two } from './format.js'

// Pick semesters, see their CGPA, download the card for exactly those
export default function Download({ semesters, picked, onPick, getToken }) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const chosen = semesters.filter((s) => picked.includes(s.semester))
  const courses = chosen.flatMap((s) => s.courses)
  const credits = courses.reduce((sum, c) => sum + c.credits, 0)
  const points = courses.reduce((sum, c) => sum + c.credits * c.points, 0)
  const average = credits ? Math.round((points * 100) / credits) / 100 : null
  const kind = chosen.length === 1 ? 'SGPA' : 'CGPA'

  async function download() {
    setBusy(true)
    setError('')
    try {
      await downloadCard(getToken, chosen.map((s) => s.semester))
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="card download" aria-label="Download your card">
      <h2>Which semesters go on the card?</h2>
      <div className="actions">
        {semesters.map(({ semester }) => {
          const on = picked.includes(semester)
          return (
            <button type="button" key={semester} className={`chip${on ? ' on' : ''}`} aria-pressed={on}
              onClick={() => onPick(on ? picked.filter((n) => n !== semester) : [...picked, semester])}>
              Semester {semester}
            </button>
          )
        })}
      </div>
      <p aria-live="polite">
        {chosen.length ? `${kind} for your selection: ${two(average)}` : 'Select at least one semester.'}
      </p>
      <button type="button" className="btn" disabled={busy || !chosen.length} onClick={download}>
        {busy ? 'Making your card' : `Download ${kind} card`}
      </button>
      <p className="soft">A PDF with your card and the full calculation, marked as unofficial.</p>
      {error && <p className="note" role="alert">{error}</p>}
    </section>
  )
}

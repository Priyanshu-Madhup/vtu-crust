import { useRef, useState } from 'react'
import Dropdown from './Dropdown.jsx'
import { plural, two } from './format.js'

export const ACCEPT = '.pdf,.jpg,.jpeg,.png,.webp'

export function FilePicker({ onFiles, busy, className, children }) {
  const input = useRef(null)

  return (
    <>
      <button type="button" className={className} disabled={busy} onClick={() => input.current.click()}>
        {children}
      </button>
      <input
        ref={input}
        type="file"
        multiple
        accept={ACCEPT}
        hidden
        onChange={(e) => {
          onFiles([...e.target.files])
          e.target.value = ''
        }}
      />
    </>
  )
}

// a button that asks for a second press before doing something that cannot be undone
export function Confirm({ className, busy, ask, onConfirm, children }) {
  const [armed, setArmed] = useState(false)
  return (
    <button
      type="button"
      className={className}
      disabled={busy}
      onBlur={() => setArmed(false)}
      onClick={() => {
        setArmed(!armed)
        if (armed) onConfirm()
      }}
    >
      {armed ? ask : children}
    </button>
  )
}

function EditRow({ course, busy, onSave, onRestore, onCancel }) {
  const [result, setResult] = useState(['P', 'A'].includes(course.result) ? course.result : 'F')

  return (
    <li className="editing">
      <form
        onSubmit={(e) => {
          e.preventDefault()
          const form = new FormData(e.target)
          onSave({
            internal: Number(form.get('internal')),
            external: Number(form.get('external')),
            result: form.get('result'),
          })
        }}
      >
        <b>{course.title ?? course.code}</b>
        <label>
          Internal
          <input name="internal" type="number" min="0" max="100" required autoFocus defaultValue={course.internal} />
        </label>
        <label>
          External
          <input name="external" type="number" min="0" max="100" required defaultValue={course.external} />
        </label>
        <label>
          Result
          <Dropdown
            name="result"
            value={result}
            options={[['P', 'Pass'], ['F', 'Fail'], ['A', 'Absent']]}
            onChange={setResult}
          />
        </label>
        <div className="actions">
          <button className="btn" disabled={busy}>
            Save marks
          </button>
          <button type="button" className="btn ghost" onClick={onCancel}>
            Cancel
          </button>
          {course.edited && (
            <button type="button" className="btn ghost" disabled={busy} onClick={onRestore}>
              Restore uploaded marks
            </button>
          )}
        </div>
      </form>
    </li>
  )
}

export default function SemesterCard({ semester, busy, onFiles, onEdit, onRestore, onRemove, onDownload }) {
  const [editing, setEditing] = useState(null)

  return (
    <article className="card semester" id={`sem-${semester.semester}`}>
      <header>
        <div>
          <h2>Semester {semester.semester}</h2>
          <p className="soft">
            {plural(semester.courses.length, 'subject')}, {plural(semester.credits, 'credit')}
          </p>
        </div>
        <p className="sgpa">
          <span className="label">SGPA</span>
          <b>{two(semester.sgpa)}</b>
        </p>
      </header>
      <ul className="items">
        {semester.courses.map((course) =>
          editing === course.code ? (
            <EditRow
              key={course.code}
              course={course}
              busy={busy}
              onCancel={() => setEditing(null)}
              onSave={async (marks) => (await onEdit(course.code, marks)) && setEditing(null)}
              onRestore={async () => (await onRestore(course.code)) && setEditing(null)}
            />
          ) : (
            <li key={course.code}>
              <span className={`dot${course.points >= 9 ? ' solid' : ''}${course.points === 0 ? ' fail' : ''}`}>
                {course.grade}
              </span>
              <div>
                <b title={course.title ?? course.code}>{course.title ?? course.code}</b>
                <span className="soft">
                  {course.code} · {plural(course.credits, 'credit')}
                  {course.edited && ' · edited by you'}
                </span>
              </div>
              <p className="marks">
                <em>{course.total ?? course.grade}</em>
                <span className="soft">
                  {course.total == null ? 'grade card' : `${course.internal} + ${course.external}`}
                  {course.improved_from != null && `, was ${course.improved_from}`}
                </span>
              </p>
              <button
                type="button"
                className="pencil"
                aria-label={`Edit marks for ${course.title ?? course.code}`}
                onClick={() => setEditing(course.code)}
              >
                <svg viewBox="0 0 24 24" aria-hidden="true">
                  <path d="M4 20h4L19 9a2.8 2.8 0 00-4-4L4 16v4zM13.5 6.5l4 4" />
                </svg>
              </button>
            </li>
          ),
        )}
      </ul>
      <div className="actions">
        <FilePicker className="btn ghost grow" onFiles={onFiles} busy={busy}>
          Add revaluation or makeup result
        </FilePicker>
        <button type="button" className="btn ghost" disabled={busy} onClick={onDownload}>
          Download SGPA card
        </button>
        <Confirm className="btn ghost" busy={busy} ask="Press again to remove" onConfirm={onRemove}>
          Remove semester
        </Confirm>
      </div>
    </article>
  )
}

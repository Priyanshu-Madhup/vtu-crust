import { useEffect, useRef, useState } from 'react'
import { useUser } from '@clerk/react'
import { AVATARS, toPng } from './avatars.js'
import Combobox from './Combobox.jsx'
import Dropdown from './Dropdown.jsx'
import Phone from './Phone.jsx'
import { tidyPhone } from './countries.js'

const API = import.meta.env.VITE_API_URL || 'http://localhost:8000'
const REQUIRED = ['name', 'usn', 'college', 'branch', 'semester']
const BLANK = {
  name: '', usn: '', college: '', branch: '', semester: '', section: '',
  phone: '', linkedin: '', github: '', about: '',
}

// brand marks, drawn in the page's own colour
const LOGOS = {
  LinkedIn: 'M0 1.146C0 .513.526 0 1.175 0h13.65C15.474 0 16 .513 16 1.146v13.708c0 .633-.526 1.146-1.175 1.146H1.175C.526 16 0 15.487 0 14.854V1.146zm4.943 12.248V6.169H2.542v7.225h2.401zm-1.2-8.212c.837 0 1.358-.554 1.358-1.248-.015-.709-.52-1.248-1.342-1.248-.822 0-1.359.54-1.359 1.248 0 .694.521 1.248 1.327 1.248h.016zm4.908 8.212V9.359c0-.216.016-.432.08-.586.173-.431.568-.878 1.232-.878.869 0 1.216.662 1.216 1.634v3.865h2.401V9.25c0-2.22-1.184-3.252-2.764-3.252-1.274 0-1.845.7-2.165 1.193v.025h-.016a5.54 5.54 0 0 1 .016-.025V6.169h-2.4c.03.678 0 7.225 0 7.225h2.4z',
  GitHub: 'M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32-.27 2-.27.68 0 1.36.09 2 .27 1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.012 8.012 0 0 0 16 8c0-4.42-3.58-8-8-8z',
}

function Logo({ name }) {
  return (
    <svg viewBox="0 0 16 16" aria-hidden="true">
      <path d={LOGOS[name]} />
    </svg>
  )
}

function AvatarPicker() {
  const { user } = useUser()
  const photo = useRef(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  // getFile returns the picture to set, or null to remove it
  async function set(getFile) {
    setBusy(true)
    setError('')
    try {
      await user.setProfileImage({ file: await getFile() })
      await user.reload()
    } catch {
      setError('Your avatar was not changed. Try a JPG, PNG or WebP under 10 MB.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <>
      <img className="face" src={user.imageUrl} alt="Your avatar" />
      {busy && <div className="progress" style={{ width: '100%' }} />}
      <div className="avatars">
        {AVATARS.map((url, index) => (
          <button type="button" key={url} disabled={busy} onClick={() => set(() => toPng(url))}
            aria-label={`Use avatar ${index + 1}`}>
            <img src={url} alt="" />
          </button>
        ))}
      </div>
      <div className="actions">
        <button type="button" className="chip" disabled={busy} onClick={() => photo.current.click()}>
          Upload a photo
        </button>
        <input
          ref={photo}
          type="file"
          hidden
          accept="image/png,image/jpeg,image/webp"
          onChange={(e) => {
            const [file] = e.target.files
            e.target.value = ''
            if (file) set(() => file)
          }}
        />
        {user.hasImage && (
          <button type="button" className="chip" disabled={busy} onClick={() => set(() => null)}>
            Remove
          </button>
        )}
      </div>
      {error && <p className="soft" role="alert">{error}</p>}
    </>
  )
}

export default function Profile({ request, onSaved }) {
  const { user } = useUser()
  const [form, setForm] = useState(null)
  const [locked, setLocked] = useState(false)
  const [branches, setBranches] = useState([])
  const [colleges, setColleges] = useState([])
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')

  function show({ usn_locked, ...saved }) {
    setLocked(usn_locked)
    // the sign-in name is a good first guess
    setForm({ ...BLANK, name: user.fullName ?? '', ...saved, phone: tidyPhone(saved.phone) })
  }

  useEffect(() => {
    request('/api/profile')
      .then(show)
      .catch((e) => setError(e.message))
    fetch(`${API}/api/branches`)
      .then((r) => r.json())
      .then(setBranches)
      .catch(() => setBranches([]))
    fetch(`${API}/api/colleges`)
      .then((r) => r.json())
      .then(setColleges)
      .catch(() => setColleges([]))
    // show() only reads the signed-in user, who does not change while this is open
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [request])

  // the first three characters of a USN name the college
  const fromUsn = (usn) => colleges.find((c) => c.code === usn.slice(0, 3).toUpperCase())?.name

  function set(changes) {
    setForm({ ...form, ...changes })
    setMessage('')
  }

  async function save(event) {
    event.preventDefault()
    setBusy(true)
    setError('')
    setMessage('')
    try {
      show(await request('/api/profile', { method: 'PUT', body: {
        ...form, college: form.college || fromUsn(form.usn) || '', semester: Number(form.semester),
      } }))
      setMessage('Profile saved')
      onSaved()
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }

  const field = (name) => ({
    value: form[name],
    required: REQUIRED.includes(name),
    onChange: (e) => set({ [name]: e.target.value }),
  })

  if (!form) {
    return <main className="wrap">{error ? <p className="note error" role="alert">{error}</p> : <div className="progress" />}</main>
  }

  const missing = REQUIRED.filter((name) => !form[name]).length
  // branches from the server, plus the saved one if the list did not load
  const options = form.branch && !branches.includes(form.branch) ? [form.branch, ...branches] : branches

  return (
    <main className="wrap">
      <div className="profile">
        <section className="card identity" aria-label="Avatar">
          <AvatarPicker />
          <h2>{form.name || 'Your name'}</h2>
          <p className="soft">{user.primaryEmailAddress?.emailAddress}</p>
        </section>

        <section className="card">
          <h2>About you</h2>
          <p className="soft">
            {missing ? `Fields marked * are required. ${missing} still empty.` : 'All required fields are filled in.'}
          </p>
          <form className="fields" onSubmit={save} style={{ marginTop: 14 }}>
            <label>Full name *<input {...field('name')} maxLength={80} autoComplete="name" /></label>
            <label>
              USN *{locked && ' (fixed by your saved results)'}
              <input {...field('usn')} readOnly={locked} maxLength={10} placeholder="1XX23CI001"
                onChange={(e) => {
                  const usn = e.target.value
                  set({ usn, college: form.college || fromUsn(usn) || '' })
                }} />
            </label>
            <div className="field full">
              <label htmlFor="college">College *</label>
              <Combobox
                id="college"
                required
                maxLength={120}
                placeholder="Search by name, district or college code"
                display={form.college || fromUsn(form.usn) || ''}
                options={colleges.map((c) => ({
                  value: c.name, label: c.name, hint: [c.code, c.district].filter(Boolean).join(', '),
                }))}
                onPick={(college) => set({ college })}
                onType={(college) => set({ college })}
              />
            </div>
            <label className="full">
              Branch *
              <Dropdown
                searchable
                value={form.branch}
                options={[['', 'Picked up from your USN'], ...options.map((name) => [name, name])]}
                onChange={(branch) => set({ branch })}
              />
            </label>
            <label>
              Current semester *
              <Dropdown
                required
                placeholder="Select"
                value={String(form.semester)}
                options={[1, 2, 3, 4, 5, 6, 7, 8].map((n) => [String(n), `Semester ${n}`])}
                onChange={(semester) => set({ semester })}
              />
            </label>
            <label>Section<input {...field('section')} maxLength={5} /></label>
            <div className="field full">
              <label htmlFor="phone">Phone</label>
              <Phone value={form.phone} onChange={(phone) => set({ phone })} />
            </div>
            <label>
              LinkedIn
              <span className="with-logo">
                <Logo name="LinkedIn" />
                <input {...field('linkedin')} maxLength={200} placeholder="linkedin.com/in/yourname" />
              </span>
            </label>
            <label>
              GitHub
              <span className="with-logo">
                <Logo name="GitHub" />
                <input {...field('github')} maxLength={200} placeholder="github.com/yourname" />
              </span>
            </label>
            <label className="full">About<textarea {...field('about')} rows={3} maxLength={300} /></label>
            <div className="full" aria-live="polite">
              {error && <p className="note" role="alert">{error}</p>}
              {message && <p className="soft">{message}</p>}
            </div>
            <button type="submit" className="btn" disabled={busy}>{busy ? 'Saving' : 'Save profile'}</button>
          </form>
        </section>
      </div>
    </main>
  )
}

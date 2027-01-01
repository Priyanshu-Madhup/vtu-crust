import { SignInButton, SignUpButton, UserButton } from '@clerk/react'
import Overview from './Overview.jsx'

// made-up results, only to show what the dashboard looks like
const course = (grade, points) => ({ grade, points, credits: 3 })
const sample = {
  cgpa: 8.74,
  percentage: 87.4,
  student: null,
  branch: 'Computer Science and Engineering',
  semesters: [8.4, 8.65, 8.9, 9.05].map((sgpa, i) => ({
    semester: i + 1,
    sgpa,
    credits: 20,
    courses: [course('O', 10), course('A+', 9), course('A+', 9), course('A', 8), course('A', 8), course('B+', 7), course('A+', 9)],
  })),
}

const FEATURES = [
  ['Any copy of your result', 'A downloaded PDF, a scan or a photo of the marks card.'],
  ['Revaluation and makeup', 'Add the new sheet and the better marks count for each subject.'],
  ['Fix a mark yourself', 'Tap the pencil on any subject. Your SGPA and CGPA update at once.'],
  ['Every 2022 scheme branch', 'Credits for electives included, picked up from your USN.'],
]

const STEPS = [
  ['Create an account', 'So your semesters are still there next time.'],
  ['Upload your results', 'One semester or all eight, in any order.'],
  ['Read your CGPA', 'With SGPA for each semester, credits earned and backlogs.'],
]

// a sign-up button, or the way back for someone already signed in
function Start({ signedIn, children }) {
  if (signedIn) return <a className="btn" href="#">Go to my results</a>
  return (
    <SignUpButton mode="modal">
      <button type="button" className="btn">
        {children}
      </button>
    </SignUpButton>
  )
}

export default function Landing({ signedIn }) {
  return (
    <div className="page">
      <header className="wrap top">
        <span className="brand">
          <img src="/logo.png" alt="" />VTU Crust</span>
        <div className="account">
          {signedIn ? (
            <>
              <a className="chip on" href="#">
                My results
              </a>
              <UserButton />
            </>
          ) : (
            <>
              <SignInButton mode="modal">
                <button type="button" className="chip">
                  Sign in
                </button>
              </SignInButton>
              <SignUpButton mode="modal">
                <button type="button" className="chip on">
                  Sign up
                </button>
              </SignUpButton>
            </>
          )}
        </div>
      </header>

      <main className="wrap landing">
        <section className="pitch">
          <h1>Know your CGPA without doing the maths</h1>
          <p>
            Upload your VTU results once. VTU Crust works out every SGPA and your CGPA, and keeps them
            ready for next semester.
          </p>
          <Start signedIn={signedIn}>Get started</Start>
        </section>

        <section className="preview" aria-label="Example dashboard with made-up results">
          <div inert>
            <Overview result={sample} />
          </div>
          <p className="soft">An example with made-up results.</p>
        </section>

        <section className="features">
          {FEATURES.map(([title, text]) => (
            <div className="card" key={title}>
              <h2>{title}</h2>
              <p className="soft">{text}</p>
            </div>
          ))}
        </section>

        <section className="card">
          <h2>How it works</h2>
          <ol className="steps">
            {STEPS.map(([title, text], i) => (
              <li key={title}>
                <span className="dot solid">{i + 1}</span>
                <div>
                  <b>{title}</b>
                  <span className="soft">{text}</span>
                </div>
              </li>
            ))}
          </ol>
        </section>

        <section className="card hero closing">
          <div>
            <h2>Your files are never kept</h2>
            <p className="soft">
              Only your marks and profile details are saved to your account, and you can delete them whenever
              you like.
            </p>
          </div>
          <Start signedIn={signedIn}>Create your account</Start>
        </section>
      </main>

      <footer className="wrap soft">
        <p>Photos and scans are sent to an outside service to be read, including the name and USN on them.</p>
        <p>An unofficial student tool, not affiliated with VTU. Your official grade card is the final word.</p>
      </footer>
    </div>
  )
}

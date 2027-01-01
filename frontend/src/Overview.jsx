import { plural, two } from './format.js'

// The summary cards, used by the dashboard and (with sample data) by the landing page
const DEGREE_CREDITS = 160
const SEMESTERS = [1, 2, 3, 4, 5, 6, 7, 8]
const GRADES = ['O', 'A+', 'A', 'B+', 'B', 'C', 'P', 'F']

// SGPA of all eight semesters; the ones not uploaded yet stay as stubs
function Bars({ semesters }) {
  return (
    <div className="bars">
      {SEMESTERS.map((number) => {
        const found = semesters.find((s) => s.semester === number)
        return (
          <button
            type="button"
            key={number}
            disabled={!found}
            aria-label={found ? `Semester ${number}, SGPA ${two(found.sgpa)}` : `Semester ${number}, not uploaded`}
            onClick={() => document.getElementById(`sem-${number}`)?.scrollIntoView({ behavior: 'smooth' })}
          >
            <span className="value">{found ? two(found.sgpa) : ''}</span>
            <span className="well">
              <i style={{ height: found ? `${(found.sgpa ?? 0) * 10}%` : '4px' }} />
            </span>
            <span className="axis">S{number}</span>
          </button>
        )
      })}
    </div>
  )
}

function Track({ value }) {
  return (
    <div className="track">
      <i style={{ width: `${Math.min(value, 1) * 100}%` }} />
    </div>
  )
}

export default function Overview({ result }) {
  const courses = result.semesters.flatMap((s) => s.courses)
  const credits = result.semesters.reduce((sum, s) => sum + s.credits, 0)
  const earned = courses.filter((c) => c.points > 0).reduce((sum, c) => sum + c.credits, 0)
  const backlogs = courses.filter((c) => c.points === 0).length
  const grades = GRADES.map((g) => [g, courses.filter((c) => c.grade === g).length]).filter(([, n]) => n)
  const most = Math.max(...grades.map(([, n]) => n), 1)
  const { student, branch } = result

  return (
    <div className="dashboard">
      <section className="card hero summary" aria-label="Overall result">
        <h2 className="label">Your CGPA</h2>
        <p className="huge">{two(result.cgpa)}</p>
        <p className="soft">
          {result.percentage == null ? 'NA' : `${result.percentage}%`} across{' '}
          {plural(result.semesters.length, 'semester')}
        </p>
        <div className="who">
          {result.name && <b>{result.name}</b>}
          {branch && <b>{branch.replace(/\(/, ' (')}</b>}
          {student && (
            <span className="soft">
              {student.usn}, admitted in {student.year}
              {student.lateral_entry && ' through lateral entry'}
            </span>
          )}
        </div>
      </section>

      <div className="stats">
        <div className="card">
          <h2 className="label">Credits earned</h2>
          <p className="big">{earned}</p>
          {student?.lateral_entry ? (
            <p className="soft">{credits} counted in CGPA</p>
          ) : (
            <>
              <p className="soft">of {DEGREE_CREDITS} for the degree</p>
              <Track value={earned / DEGREE_CREDITS} />
            </>
          )}
        </div>
        <div className="card">
          <h2 className="label">To clear</h2>
          <p className="big">{backlogs}</p>
          <p className="soft">{backlogs ? 'failed or absent subjects' : 'no backlogs'}</p>
        </div>
      </div>

      <section className="card chart">
        <h2>SGPA by semester</h2>
        <Bars semesters={result.semesters} />
      </section>

      <section className="card">
        <h2>Grades</h2>
        {grades.map(([grade, n]) => (
          <div className="grade-row" key={grade}>
            <div className="split">
              <span>{grade}</span>
              <b>{plural(n, 'subject')}</b>
            </div>
            <Track value={n / most} />
          </div>
        ))}
      </section>
    </div>
  )
}

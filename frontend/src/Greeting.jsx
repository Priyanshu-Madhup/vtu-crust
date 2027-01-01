import { useEffect, useState } from 'react'
import { useUser } from '@clerk/react'
import { two } from './format.js'

const QUOTES = [
  ['Education is the most powerful weapon which you can use to change the world.', 'Nelson Mandela'],
  ['The roots of education are bitter, but the fruit is sweet.', 'Aristotle'],
  ['Genius is one per cent inspiration and ninety-nine per cent perspiration.', 'Thomas Edison'],
  ['Arise, awake, and stop not till the goal is reached.', 'Swami Vivekananda'],
  ['Nothing in life is to be feared, it is only to be understood.', 'Marie Curie'],
  ['Learning without thought is labour lost; thought without learning is perilous.', 'Confucius'],
  ['You have to dream before your dreams can come true.', 'A. P. J. Abdul Kalam'],
  ['Chance favours only the prepared mind.', 'Louis Pasteur'],
  ['The beautiful thing about learning is that no one can take it away from you.', 'B. B. King'],
  ['Knowledge is power.', 'Francis Bacon'],
  ['Real knowledge is to know the extent of one’s ignorance.', 'Confucius'],
  ['While we teach, we learn.', 'Seneca'],
  ['The mind is not a vessel to be filled, but a fire to be kindled.', 'Plutarch'],
  ['What we learn with pleasure we never forget.', 'Alfred Mercier'],
]

const LAST = 'quote'

// the one after the last shown, so it changes every time and none is skipped
function nextQuote() {
  const last = localStorage.getItem(LAST)
  return last === null ? Math.floor(Math.random() * QUOTES.length) : (Number(last) + 1) % QUOTES.length
}

// what the marks say, in a sentence or two
function message({ cgpa, semesters }) {
  const backlogs = semesters.flatMap((s) => s.courses).filter((c) => c.points === 0).length
  const [before, latest] = semesters.slice(-2)
  const rise = latest && latest.sgpa - before.sgpa

  const standing =
    backlogs > 0 ? `You have ${backlogs === 1 ? 'one subject' : `${backlogs} subjects`} to clear. One good attempt turns that around.`
    : cgpa >= 9 ? 'Wow, you are performing brilliantly. This is outstanding work.'
    : cgpa >= 8 ? 'You are doing really well. 9 is within reach.'
    : cgpa >= 7 ? 'Good, solid work. A few stronger subjects will lift you past 8.'
    : 'Every semester is a fresh start. Steady effort will move this number.'

  return rise > 0 ? `${standing} Your SGPA rose by ${two(rise)} last semester.` : standing
}

export default function Greeting({ result }) {
  const { user } = useUser()
  const name = (result.name || user.fullName || '').split(' ')[0]
  // a new quote each time the greeting appears
  const [index] = useState(nextQuote)
  useEffect(() => localStorage.setItem(LAST, index), [index])
  const [quote, author] = QUOTES[index] ?? QUOTES[0]

  return (
    <div className="greeting">
      <div>
        <h2>Hello{name && `, ${name}`}</h2>
        <p className="soft">{message(result)}</p>
      </div>
      <blockquote>
        “{quote}”
        <cite>{author}</cite>
      </blockquote>
    </div>
  )
}

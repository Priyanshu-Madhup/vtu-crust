import { useState } from 'react'
import Combobox from './Combobox.jsx'
import { COUNTRIES, flag } from './countries.js'

const options = COUNTRIES.map((c) => ({ key: c.iso, value: c.iso, label: c.name, hint: `+${c.dial}`, icon: flag(c.iso) }))
// several countries share +1 and +7; show the largest for a saved number
const PREFER = { 1: 'US', 7: 'RU' }

// The value is "+91 9876543210"
export default function Phone({ value, onChange }) {
  const match = /^\+(\d+) ?(.*)$/.exec(value)
  const number = match ? match[2] : value
  const [iso, setIso] = useState(() => {
    const dial = match?.[1] ?? '91'
    return PREFER[dial] ?? COUNTRIES.find((c) => c.dial === dial)?.iso ?? 'IN'
  })
  const country = COUNTRIES.find((c) => c.iso === iso)
  const join = (dial, digits) => (digits ? `+${dial} ${digits}` : '')

  return (
    <div className="phone">
      <Combobox
        className="code"
        label={`Country code, ${country.name}`}
        display={`+${country.dial}`}
        leading={flag(iso)}
        options={options}
        onPick={(next) => {
          setIso(next)
          onChange(join(COUNTRIES.find((c) => c.iso === next).dial, number))
        }}
      />
      <input id="phone" type="tel" inputMode="numeric" autoComplete="tel-national" maxLength={15}
        pattern="[0-9 ]{6,15}" title="6 to 15 digits" value={number}
        onChange={(e) => onChange(join(country.dial, e.target.value.replace(/[^0-9 ]/g, '')))} />
    </div>
  )
}

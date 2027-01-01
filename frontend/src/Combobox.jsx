import { useId, useState } from 'react'

const SHOWN = 80

// A text box with a searchable list under it
export default function Combobox({ id, display, options, onPick, onType, className = '', label, leading, fixed, selected, ...input }) {
  const list = useId()
  const [query, setQuery] = useState(null) // what is being typed, or null
  const [open, setOpen] = useState(false)
  const [active, setActive] = useState(0)

  const words = (query ?? '').toLowerCase().split(/\s+/).filter(Boolean)
  const found = options
    .filter((o) => {
      const text = `${o.label} ${o.hint}`.toLowerCase()
      return words.every((w) => text.includes(w))
    })
    .slice(0, SHOWN)
  const shown = open && found.length > 0

  // opens on the current choice
  function show() {
    const at = Math.max(0, options.findIndex((o) => o.value === selected))
    setOpen(true)
    setActive(at)
    requestAnimationFrame(() => document.getElementById(`${list}-${at}`)?.scrollIntoView({ block: 'nearest' }))
  }

  function close() {
    setOpen(false)
    setQuery(null)
  }

  function pick(option) {
    onPick(option.value)
    close()
  }

  function keys(e) {
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      e.preventDefault()
      if (!shown) return show()
      const next = (active + (e.key === 'ArrowDown' ? 1 : -1) + found.length) % found.length
      setActive(next)
      document.getElementById(`${list}-${next}`)?.scrollIntoView({ block: 'nearest' })
    } else if (fixed && !shown && (e.key === 'Enter' || e.key === ' ')) {
      e.preventDefault()
      show()
    } else if (e.key === 'Enter' && shown) {
      e.preventDefault()
      pick(found[Math.min(active, found.length - 1)])
    } else if (e.key === 'Escape') {
      close()
    }
  }

  return (
    <div className={`combo ${className}`}>
      {leading && <img className="lead" src={leading} alt="" />}
      <input
        {...input}
        id={id}
        aria-label={label}
        role="combobox"
        aria-expanded={shown}
        aria-controls={list}
        aria-autocomplete="list"
        aria-activedescendant={shown ? `${list}-${active}` : undefined}
        autoComplete="off"
        value={query ?? display}
        inputMode={fixed ? 'none' : undefined}
        onFocus={(e) => {
          // focus alone does not open: a failed form check focuses fields too
          if (!fixed) e.target.select()
        }}
        onClick={show}
        onBlur={close}
        onKeyDown={keys}
        onChange={(e) => {
          if (fixed) return
          setQuery(e.target.value)
          setOpen(true)
          setActive(0)
          onType?.(e.target.value)
        }}
      />
      {shown && (
        <ul id={list} role="listbox">
          {found.map((option, index) => (
            <li key={option.key ?? option.value} id={`${list}-${index}`} role="option"
              aria-selected={index === active} className={index === active ? 'on' : ''}
              onMouseDown={(e) => e.preventDefault()} onMouseMove={() => setActive(index)}
              onClick={(e) => {
                e.preventDefault()
                pick(option)
              }}>
              <span className="name">
                {option.icon && <img className="flag" src={option.icon} alt="" loading="lazy" />}
                {option.label}
              </span>
              <span>{option.hint}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

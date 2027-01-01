import Combobox from './Combobox.jsx'

// Every "choose one" box in the app. options: [value, label]; searchable ones also filter as you type.
export default function Dropdown({ value, options, onChange, searchable, name, ...input }) {
  const chosen = options.find(([v]) => v === value)

  return (
    <>
      <Combobox
        {...input}
        className="pick"
        fixed={!searchable}
        display={chosen?.[1] ?? ''}
        selected={value}
        options={options.map(([v, label]) => ({ value: v, label, hint: '' }))}
        onPick={onChange}
      />
      {name && <input type="hidden" name={name} value={value} />}
    </>
  )
}

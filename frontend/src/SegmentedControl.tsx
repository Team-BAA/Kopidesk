import { useId } from "react"

export default function SegmentedControl<T extends string>({ label, options, selected, onSelect }: {
  label: string
  options: ReadonlyArray<{ id: T, name: string }>
  selected: T
  onSelect: (id: T) => void
}) {
  const name = useId()
  return <fieldset className="segmented-control">
    <legend>{label}</legend>
    <div className="segments">{options.map(option =>
      <label key={option.id}>
        <input type="radio" name={name} value={option.id} checked={option.id === selected}
          onChange={() => onSelect(option.id)} />
        <span>{option.name}</span>
      </label>)}</div>
  </fieldset>
}

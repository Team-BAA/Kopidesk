import { useId } from "react"

export default function SegmentedControl<T extends string>({ label, options, selected, onSelect, slide }: {
  slide?: boolean
  label: string
  options: ReadonlyArray<{ id: T, name: string }>
  selected: T
  onSelect: (id: T) => void
}) {
  const name = useId()
  return <fieldset className="segmented-control">
    <legend>{label}</legend>
    <div className={slide ? "segments sliding" : "segments"}>
      {slide && <i aria-hidden="true" style={{ width: (100 / options.length) + "%", transform: `translateX(${options.findIndex(option => option.id === selected) * 100}%)` }} />}{options.map(option =>
      <label key={option.id}>
        <input type="radio" name={name} value={option.id} checked={option.id === selected}
          onChange={() => onSelect(option.id)} />
        <span>{option.name}</span>
      </label>)}</div>
  </fieldset>
}

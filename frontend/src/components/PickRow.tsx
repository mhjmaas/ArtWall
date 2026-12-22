import CheckMark from "./CheckMark";

interface PickRowProps {
  name: string;
  detail?: string;
  checked: boolean;
  onChange: (checked: boolean) => void;
}

/** A choice to check, as wide as what it is in. */
export default function PickRow({
  name,
  detail,
  checked,
  onChange,
}: PickRowProps) {
  return (
    <label className="pick-row">
      <input
        type="checkbox"
        checked={checked}
        onChange={(event) => onChange(event.target.checked)}
      />
      <CheckMark checked={checked} />
      <span>
        {name}
        {detail && <small>{detail}</small>}
      </span>
    </label>
  );
}

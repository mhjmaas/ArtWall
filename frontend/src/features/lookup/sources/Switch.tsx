interface SwitchProps {
  /** What is switched, as in "Use Wikidata". */
  name: string;
  on: boolean;
  onChange: (on: boolean) => void;
}

/** Whether Artwall uses a source. */
export default function Switch({ name, on, onChange }: SwitchProps) {
  return (
    <button
      type="button"
      className="switch"
      role="switch"
      aria-checked={on}
      aria-label={`Use ${name}`}
      onClick={() => onChange(!on)}
    />
  );
}

/** The same beside the title of a source, with its state in a word. */
export function TitleSwitch(props: SwitchProps) {
  return (
    <span className="source-on">
      <span aria-hidden="true">{props.on ? "On" : "Off"}</span>
      <Switch {...props} />
    </span>
  );
}

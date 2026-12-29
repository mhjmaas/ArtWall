import { useMessages } from "@/hooks/useMessages";
import { messages } from "./messages";

interface SwitchProps {
  /** What switching it on does, as in "Use Wikidata". */
  label: string;
  on: boolean;
  onChange: (on: boolean) => void;
}

/** Whether Artwall uses a source. */
export default function Switch({ label, on, onChange }: SwitchProps) {
  return (
    <button
      type="button"
      className="switch"
      role="switch"
      aria-checked={on}
      aria-label={label}
      onClick={() => onChange(!on)}
    />
  );
}

/** The same beside the title of a source, with its state in a word. */
export function TitleSwitch(props: SwitchProps) {
  const words = useMessages(messages);
  return (
    <span className="source-on">
      <span aria-hidden="true">{props.on ? words.on : words.off}</span>
      <Switch {...props} />
    </span>
  );
}

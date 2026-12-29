import type { ReactNode } from "react";
import { useMessages } from "@/hooks/useMessages";
import { messages } from "./messages";

/** A part of the setup, what was chosen for it, and the way to change it. */
export interface ReadyRow {
  name: string;
  /** Null while it loads. */
  value: string | null;
  onChange: () => void;
}

interface ReadyStepProps {
  rows: ReadyRow[];
  /** What happens next, in a sentence. */
  text: string;
  /** The ways to start. */
  children: ReactNode;
}

/** The last step: what was set up, each with "Change", and the ways to start. */
export default function ReadyStep({ rows, text, children }: ReadyStepProps) {
  const { ready } = useMessages(messages);
  return (
    <section className="first-setup-panel" aria-labelledby="ready-heading">
      <h2 id="ready-heading">{ready.title}</h2>
      <ul className="ready-rows" aria-label={ready.label}>
        {rows.map(({ name, value, onChange }) => (
          <li key={name}>
            <b>{name}</b>
            <span>{value ?? "…"}</span>
            <button
              type="button"
              className="text-link"
              aria-label={ready.changeOne(name)}
              onClick={onChange}
            >
              {ready.change}
            </button>
          </li>
        ))}
      </ul>
      <p className="first-setup-hint">{text}</p>
      <div className="first-setup-actions">{children}</div>
    </section>
  );
}

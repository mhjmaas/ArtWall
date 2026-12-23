import type { ReactNode } from "react";

interface StepPanelProps {
  /** None where the content has a heading of its own. */
  title?: string;
  hint?: string;
  children: ReactNode;
}

/** What a step sets up, in the label beside its question. */
export default function StepPanel({ title, hint, children }: StepPanelProps) {
  return (
    <section
      className="first-setup-panel"
      aria-labelledby={title && "first-setup-panel-heading"}
    >
      {title && <h2 id="first-setup-panel-heading">{title}</h2>}
      {hint && <p className="first-setup-hint">{hint}</p>}
      {children}
    </section>
  );
}

import type { ReactNode } from "react";

interface StepPanelProps {
  /** None where the content has a heading of its own. */
  title?: string;
  hint?: string;
  children: ReactNode;
}

/** The label beside a step's question, with what the step sets up. */
export default function StepPanel({ title, hint, children }: StepPanelProps) {
  return (
    <section
      className="first-setup-panel label-card"
      aria-labelledby={title && "first-setup-panel-heading"}
    >
      {title && <h2 id="first-setup-panel-heading">{title}</h2>}
      {hint && <p className="first-setup-hint">{hint}</p>}
      {children}
    </section>
  );
}

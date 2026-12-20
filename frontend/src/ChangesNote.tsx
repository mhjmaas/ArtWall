import type { ReactNode } from "react";

interface ChangesNoteProps {
  count: number;
  /** What there is to say without changes. Phones have no room to show it. */
  children: ReactNode;
}

/** Counts the unsaved changes, between the two buttons on a form's ledge. */
export default function ChangesNote({ count, children }: ChangesNoteProps) {
  if (count === 0) {
    return <span className="max-sm:sr-only">{children}</span>;
  }
  return (
    <>
      {count} {count === 1 ? "change" : "changes"}
      <span className="max-sm:sr-only">, not saved yet</span>
    </>
  );
}

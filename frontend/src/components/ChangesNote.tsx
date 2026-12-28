import type { ReactNode } from "react";
import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";

interface ChangesNoteProps {
  count: number;
  /** What there is to say without changes. Phones have no room to show it. */
  children: ReactNode;
}

/** Counts the unsaved changes, between the two buttons on a form's ledge. */
export default function ChangesNote({ count, children }: ChangesNoteProps) {
  const { unsaved } = useMessages(sharedMessages).forms;
  if (count === 0) {
    return <span className="max-sm:sr-only">{children}</span>;
  }
  return unsaved(count, (words) => (
    <span className="max-sm:sr-only">{words}</span>
  ));
}

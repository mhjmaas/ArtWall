import { useId, useLayoutEffect, useRef } from "react";

interface QuestionDialogProps {
  title: string;
  text: string;
  /** Says no. It is the main button, because it loses nothing. */
  keepLabel: string;
  onKeep: () => void;
  confirmLabel: string;
  onConfirm: () => void;
}

/** Asks before something is lost, on a small label above the ledge. */
export default function QuestionDialog({
  title,
  text,
  keepLabel,
  onKeep,
  confirmLabel,
  onConfirm,
}: QuestionDialogProps) {
  const headingId = useId();
  const textId = useId();
  const dialogRef = useRef<HTMLDialogElement>(null);
  useLayoutEffect(() => {
    const dialog = dialogRef.current;
    dialog?.showModal();
    // Gives the focus back to where it was, while it is still in the page.
    return () => dialog?.close();
  }, []);

  return (
    <dialog
      ref={dialogRef}
      className="question-dialog label-card"
      role="alertdialog"
      aria-labelledby={headingId}
      aria-describedby={textId}
      onKeyDown={(event) => {
        if (event.key === "Escape") {
          // The page has a meaning for this key too.
          event.preventDefault();
          event.stopPropagation();
          onKeep();
        }
      }}
      onCancel={(event) => {
        event.preventDefault();
        onKeep();
      }}
    >
      <h2 id={headingId}>{title}</h2>
      <p id={textId}>{text}</p>
      <div className="flex flex-wrap gap-2">
        <button
          type="button"
          className="button button-filled"
          autoFocus
          onClick={onKeep}
        >
          {keepLabel}
        </button>
        <button type="button" className="button" onClick={onConfirm}>
          {confirmLabel}
        </button>
      </div>
    </dialog>
  );
}

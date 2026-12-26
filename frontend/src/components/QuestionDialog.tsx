import { useId, useLayoutEffect, useRef } from "react";
import { placeOverFoot } from "@/lib/placeOverFoot";

interface QuestionDialogProps {
  className?: string;
  title: string;
  text: string;
  /** Says no. It is the main button, because it loses nothing. */
  keepLabel: string;
  onKeep: () => void;
  confirmLabel: string;
  onConfirm: () => void;
}

/**
 * Asks before something is lost, on a small label above the ledge, or over the foot of
 * the card that it is in.
 */
export default function QuestionDialog({
  className = "",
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
  const keepRef = useRef<HTMLButtonElement>(null);
  useLayoutEffect(() => {
    const dialog = dialogRef.current;
    const stopPlacing = dialog ? placeOverFoot(dialog) : undefined;
    dialog?.showModal();
    keepRef.current?.focus();
    return () => {
      stopPlacing?.();
      // Gives the focus back to where it was, while it is still in the page.
      dialog?.close();
    };
  }, []);

  return (
    <dialog
      ref={dialogRef}
      className={`question-dialog label-card ${className}`}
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
      <div className="question-words">
        <h2 id={headingId}>{title}</h2>
        <p id={textId}>{text}</p>
      </div>
      <div className="flex flex-wrap gap-2">
        <button
          type="button"
          className="button"
          onClick={({ detail: clicks }) => {
            // It can be where the button was that asked, and be hit by the second
            // click of a double click.
            if (clicks <= 1) {
              onConfirm();
            } else {
              keepRef.current?.focus();
            }
          }}
        >
          {confirmLabel}
        </button>
        <button
          ref={keepRef}
          type="button"
          className="button button-filled"
          onClick={onKeep}
        >
          {keepLabel}
        </button>
      </div>
    </dialog>
  );
}

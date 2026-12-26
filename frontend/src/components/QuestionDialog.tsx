import { useId, useLayoutEffect, useRef } from "react";
import { milliseconds } from "@/lib/motion";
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
 * the card that it is in. The dialog and its backdrop animate in and out together.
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
  const closingRef = useRef(false);
  const mountedRef = useRef(true);
  const fallbackRef = useRef<number | null>(null);

  useLayoutEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) {
      return;
    }
    mountedRef.current = true;
    const stopPlacing = placeOverFoot(dialog);
    dialog.showModal();
    keepRef.current?.focus();
    return () => {
      if (fallbackRef.current !== null) {
        window.clearTimeout(fallbackRef.current);
      }
      mountedRef.current = false;
      stopPlacing?.();
      // Gives the focus back to where it was, while it is still in the page.
      dialog.close();
    };
  }, []);

  const close = (action: () => void) => {
    const dialog = dialogRef.current;
    if (!dialog || closingRef.current) {
      return;
    }
    closingRef.current = true;
    dialog.dataset.state = "closing";
    const style = getComputedStyle(dialog);
    const duration =
      milliseconds(style.animationDuration) + milliseconds(style.animationDelay);
    const finish = () => {
      if (fallbackRef.current !== null) {
        window.clearTimeout(fallbackRef.current);
        fallbackRef.current = null;
      }
      dialog.removeEventListener("animationend", finish);
      if (!mountedRef.current) {
        return;
      }
      dialog.close();
      action();
    };
    if (duration <= 0) {
      finish();
      return;
    }
    dialog.addEventListener("animationend", finish);
    fallbackRef.current = window.setTimeout(finish, duration + 50);
  };

  return (
    <dialog
      ref={dialogRef}
      className={`question-dialog label-card ${className}`}
      data-state="open"
      role="alertdialog"
      aria-labelledby={headingId}
      aria-describedby={textId}
      onKeyDown={(event) => {
        if (event.key === "Escape") {
          // The page has a meaning for this key too.
          event.preventDefault();
          event.stopPropagation();
          close(onKeep);
        }
      }}
      onCancel={(event) => {
        event.preventDefault();
        close(onKeep);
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
              close(onConfirm);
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
          onClick={() => close(onKeep)}
        >
          {keepLabel}
        </button>
      </div>
    </dialog>
  );
}

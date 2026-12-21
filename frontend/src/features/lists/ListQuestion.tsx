import { useEffect, useId, useRef } from "react";
import type { Question } from "./wording";

interface ListQuestionProps {
  question: Question;
  onConfirm: () => void;
  onCancel: () => void;
}

/** Asks in the panel before a change that cannot be undone. Cancel has the focus. */
export default function ListQuestion({
  question,
  onConfirm,
  onCancel,
}: ListQuestionProps) {
  const titleId = useId();
  const textId = useId();
  const cancelRef = useRef<HTMLButtonElement>(null);
  useEffect(() => cancelRef.current?.focus(), [question.title]);

  return (
    <div
      className="list-question"
      role="alertdialog"
      aria-labelledby={titleId}
      aria-describedby={textId}
      onKeyDown={(event) => {
        if (event.key === "Escape") {
          // The setup page closes with this key too.
          event.stopPropagation();
          onCancel();
        }
      }}
    >
      <p>
        <b id={titleId}>{question.title}</b> <span id={textId}>{question.text}</span>
      </p>
      {question.confirm && (
        <button type="button" className="text-link" onClick={onConfirm}>
          {question.confirm}
        </button>
      )}
      <button
        ref={cancelRef}
        type="button"
        className="text-link"
        onClick={onCancel}
      >
        {question.cancel}
      </button>
    </div>
  );
}

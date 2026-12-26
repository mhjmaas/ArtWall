import { pressAway } from "@/lib/pressAway";

interface ElsewhereRowProps {
  /** The name of the field, as in "title". */
  field: string;
  /** What is stored now. Empty when it was cleared. */
  text: string;
  onUse: () => void;
  saving: boolean;
}

/** Under a field that a draft and somebody else both changed: what it would replace. */
export default function ElsewhereRow({
  field,
  text,
  onUse,
  saving,
}: ElsewhereRowProps) {
  return (
    <div className="found-value">
      <div className="found-text">
        {text || "Empty"}
        <span className="found-hint">
          Changed since your edit. Saving replaces it with yours.
        </span>
      </div>
      <button
        type="button"
        className="found-action"
        aria-label={`Use the saved ${field}`}
        aria-disabled={saving}
        onClick={(event) => {
          // The row goes away, so the keyboard goes on in the field.
          const control = event.currentTarget
            .closest(".edit-field")
            ?.querySelector<HTMLElement>("input, textarea, select");
          pressAway(event, onUse, () => control);
        }}
      >
        Use
      </button>
    </div>
  );
}

import { useMessages } from "@/hooks/useMessages";
import { messages } from "@/features/edit/messages";
import type { SingleField } from "@/lib/completeArtwork";
import { pressAway } from "@/lib/pressAway";

interface ElsewhereRowProps {
  field: SingleField;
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
  const { elsewhere, use } = useMessages(messages);
  return (
    <div className="found-value">
      <div className="found-text">
        {text || elsewhere.empty}
        <span className="found-hint">{elsewhere.note}</span>
      </div>
      <button
        type="button"
        className="found-action"
        aria-label={elsewhere.use[field]}
        aria-disabled={saving}
        onClick={(event) => {
          // The row goes away, so the keyboard goes on in the field.
          const control = event.currentTarget
            .closest(".edit-field")
            ?.querySelector<HTMLElement>("input, textarea, select");
          pressAway(event, onUse, () => control);
        }}
      >
        {use}
      </button>
    </div>
  );
}

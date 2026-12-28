import { useRef, type MouseEvent } from "react";
import { useMessages } from "@/hooks/useMessages";
import type { Fill, FoundField } from "@/features/edit/found/foundValues";
import type { Proposal } from "@/features/edit/found/proposals";
import { messages } from "@/features/edit/messages";
import { CheckIcon } from "@/components/icons";
import { pressAway } from "@/lib/pressAway";

interface FoundRowsProps {
  field: FoundField;
  /** What the chosen result has instead. */
  proposal: Proposal | undefined;
  onUse: (proposal: Proposal) => void;
  /** The value came from a source. */
  fill: Fill | undefined;
  /** Another number each time that the value was filled in just now. */
  litTurn: number | null;
  onLitUp: () => void;
  onUndo: () => void;
  /** The field is too narrow for the name of the source. */
  narrow?: boolean;
  saving: boolean;
}

/** Under a field: what was found for it, and where a filled in value came from. */
export default function FoundRows({
  field,
  proposal,
  onUse,
  fill,
  litTurn,
  onLitUp,
  onUndo,
  narrow = false,
  saving,
}: FoundRowsProps) {
  const words = useMessages(messages);
  const rowsRef = useRef<HTMLDivElement>(null);
  const act =
    (action: () => void) => (event: MouseEvent<HTMLButtonElement>) =>
      pressAway(
        event,
        action,
        () => rowsRef.current?.querySelector("button") ?? rowsRef.current,
      );

  return (
    <div ref={rowsRef} className="outline-none" tabIndex={-1}>
      {fill && litTurn !== null && (
        <span
          key={litTurn}
          className="found-flash"
          aria-hidden="true"
          onAnimationEnd={onLitUp}
        />
      )}
      {fill && (
        <div className="found-from">
          {/* The field itself tells it to a screen reader. */}
          <span className="found-source" aria-hidden="true">
            <CheckIcon />
            {!narrow && (
              <span className="truncate">{words.from(fill.origin)}</span>
            )}
          </span>
          <button
            type="button"
            className="found-action"
            aria-label={words.undoField[field]}
            aria-disabled={saving}
            onClick={act(onUndo)}
          >
            {words.undo}
          </button>
        </div>
      )}
      {proposal && (
        <div className="found-value">
          <div className="found-text">
            {proposal.text}
            {proposal.isNewStyle && (
              <span className="found-hint">{words.newStyle}</span>
            )}
          </div>
          <button
            type="button"
            className="found-action"
            aria-label={words.useFound[field]}
            aria-disabled={saving}
            onClick={act(() => onUse(proposal))}
          >
            {words.use}
          </button>
        </div>
      )}
    </div>
  );
}

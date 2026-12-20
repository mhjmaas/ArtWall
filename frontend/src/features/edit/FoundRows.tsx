import { useRef, type MouseEvent } from "react";
import type { Fill, Proposal } from "./foundValues";
import { pressAway } from "@/lib/pressAway";

interface FoundRowsProps {
  /** The name of the field, as in "title". */
  field: string;
  /** What the chosen result has instead. */
  proposal: Proposal | undefined;
  onUse: (proposal: Proposal) => void;
  /** The value came from a source. */
  fill: Fill | undefined;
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
  onUndo,
  narrow = false,
  saving,
}: FoundRowsProps) {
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
      {fill && (
        <div className="found-from">
          {/* The field itself tells it to a screen reader. */}
          {!narrow && (
            <span className="truncate" aria-hidden="true">
              From {fill.source}
            </span>
          )}
          <button
            type="button"
            className="found-action"
            aria-label={`Undo ${field}`}
            aria-disabled={saving}
            onClick={act(onUndo)}
          >
            Undo
          </button>
        </div>
      )}
      {proposal && (
        <div className="found-value">
          <div className="found-text">
            {proposal.text}
            {proposal.isNewStyle && (
              <span className="found-hint">
                Not in your styles yet. Using it adds it.
              </span>
            )}
          </div>
          <button
            type="button"
            className="found-action"
            aria-label={`Use this ${field}`}
            aria-disabled={saving}
            onClick={act(() => onUse(proposal))}
          >
            Use
          </button>
        </div>
      )}
    </div>
  );
}

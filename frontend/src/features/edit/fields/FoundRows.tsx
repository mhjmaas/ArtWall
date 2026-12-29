import { useRef, type MouseEvent } from "react";
import { useLangOf } from "@/hooks/useLangOf";
import { useLanguage } from "@/hooks/useLanguage";
import { useMessages } from "@/hooks/useMessages";
import type { Language } from "@/lib/language/language";
import type { Fill, FoundField } from "@/features/edit/found/foundValues";
import type { Proposal } from "@/features/edit/found/proposals";
import { messages } from "@/features/edit/messages";
import {
  isTextField,
  isWorthTelling,
  languageOfFill,
} from "@/features/edit/textLanguages";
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
  /** That of the form. */
  language: Language;
  saving: boolean;
}

/** Who gave a value that was filled in, and in which language, when that is worth
 * telling. */
function FilledFrom({
  from,
  language,
}: {
  from: string;
  language: string | null;
}) {
  const { inLanguage } = useMessages(messages);
  const cutOff = (text: string) => <span className="truncate">{text}</span>;
  return language === null ? (
    cutOff(from)
  ) : (
    <span className="edit-origin-in-language">
      {inLanguage(language, from, cutOff)}
    </span>
  );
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
  language: own,
  saving,
}: FoundRowsProps) {
  const words = useMessages(messages);
  const langOf = useLangOf();
  const { language: page } = useLanguage();
  const inLanguage =
    fill && isTextField(field) ? languageOfFill(fill, own) : null;
  // Names of artists are mostly the same in every language, so nothing tells theirs.
  const foundLanguage =
    proposal && isTextField(field) ? proposal.language : null;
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
              <FilledFrom
                from={words.from(fill.origin)}
                language={isWorthTelling(inLanguage, own, page) ? inLanguage : null}
              />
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
            <span lang={langOf(foundLanguage)}>{proposal.text}</span>
            {isWorthTelling(foundLanguage, own, page) && (
              <span className="found-hint">{words.onlyIn(foundLanguage)}</span>
            )}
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

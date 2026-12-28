import { useRef, type MouseEvent } from "react";
import { useMessages } from "@/hooks/useMessages";
import type { ChosenResult } from "./chosenResult";
import { messages, type EditWords } from "@/features/edit/messages";
import { pressAway } from "@/lib/pressAway";

/** Tell first whether the form has anything of the result yet. */
function outcomeOf(
  { result, proposals, tags, filled, othersFilled }: ChosenResult,
  words: EditWords["result"],
): string | null {
  const taken = { fields: filled.fields.length, tags: filled.tags.length };
  if (taken.fields + taken.tags > 0) {
    return words.taken(taken, result.source);
  }
  if (proposals.length === 0 && tags.length === 0) {
    return null;
  }
  return othersFilled ? words.nothingOfThisTaken : words.nothingTaken;
}

function differencesOf(
  { result, proposals, filled }: ChosenResult,
  words: EditWords["result"],
): string {
  if (proposals.length > 0) {
    return words.differs(proposals.length, result.source);
  }
  return filled.fields.length > 0
    ? words.matches(result.source)
    : words.nothingDiffers(result.source);
}

interface FillBoxProps {
  chosen: ChosenResult;
  /** The foot of the form is in view, and tells that nothing is saved yet. */
  besideForm?: boolean;
}

/** What the chosen result has, and the ways to use more than one value at once. */
export default function FillBox({ chosen, besideForm = false }: FillBoxProps) {
  const words = useMessages(messages).result;
  const { proposals, together, tags, use, undoAll, filled, unsaved, saving } =
    chosen;
  const boxRef = useRef<HTMLDivElement>(null);
  const empty = proposals.filter(({ fillsEmpty }) => fillsEmpty);
  const outcome = outcomeOf(chosen, words);
  const act = (action: () => void) => (event: MouseEvent<HTMLButtonElement>) =>
    pressAway(event, action, () => boxRef.current);

  return (
    <div ref={boxRef} className="fill-box outline-none" tabIndex={-1}>
      <p role="status">
        {outcome && <b className="fill-outcome">{outcome}</b>}{" "}
        {unsaved && !besideForm && `${words.notSaved} `}
        {differencesOf(chosen, words)}{" "}
        {proposals.length === 0 && tags.length > 0 && `${words.tagsLeft} `}
        {chosen.note}
      </p>
      {empty.length > 0 && (
        <button
          type="button"
          className="button button-filled"
          aria-disabled={saving}
          onClick={act(() => use(empty))}
        >
          {words.fillEmpty(empty.length)}
        </button>
      )}
      {together.length > empty.length && (
        <button
          type="button"
          className="button"
          aria-disabled={saving}
          onClick={act(() => use(together))}
        >
          {words.useAll}
        </button>
      )}
      {/* A single one has its own way back in the form. */}
      {filled.fields.length + filled.tags.length > 1 && (
        <button
          type="button"
          className="found-action"
          aria-disabled={saving}
          onClick={act(undoAll)}
        >
          {words.undoAll}
        </button>
      )}
    </div>
  );
}

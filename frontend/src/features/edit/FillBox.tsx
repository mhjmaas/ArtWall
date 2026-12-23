import { useRef, type MouseEvent } from "react";
import type { ChosenResult } from "./chosenResult";
import { pressAway } from "@/lib/pressAway";

const counted = (count: number, one: string) =>
  `${count} ${count === 1 ? one : `${one}s`}`;

/** Tell first whether the form has anything of the result yet. */
function outcomeOf({ result, proposals, tags, filled, othersFilled }: ChosenResult) {
  const parts = [
    filled.fields.length > 0 &&
      `${counted(filled.fields.length, "field")} filled in`,
    filled.tags.length > 0 && `${counted(filled.tags.length, "tag")} added`,
  ].filter(Boolean);
  if (parts.length > 0) {
    return `${parts.join(" and ")} from ${result.source}.`;
  }
  if (proposals.length === 0 && tags.length === 0) {
    return null;
  }
  return othersFilled
    ? "Nothing of this result filled in yet."
    : "Nothing filled in yet.";
}

function differencesOf({ result, proposals, tags, filled }: ChosenResult): string {
  const count = proposals.length;
  if (count > 0) {
    const values =
      count === 1 ? "one value that differs" : `${count} values that differ`;
    return `${result.source} has ${values} from yours.`;
  }
  const rest =
    tags.length > 0 ? " Its tags are under Tags, to add one at a time." : "";
  return filled.fields.length > 0
    ? `Your details now match ${result.source}.${rest}`
    : `${result.source} has nothing that differs from yours.${rest}`;
}

interface FillBoxProps {
  chosen: ChosenResult;
  /** The foot of the form is in view, and tells that nothing is saved yet. */
  besideForm?: boolean;
}

/** What the chosen result has, and the ways to use more than one value at once. */
export default function FillBox({ chosen, besideForm = false }: FillBoxProps) {
  const { proposals, use, undoAll, filled, unsaved, saving } = chosen;
  const boxRef = useRef<HTMLDivElement>(null);
  const empty = proposals.filter(({ fillsEmpty }) => fillsEmpty);
  const outcome = outcomeOf(chosen);
  const act = (action: () => void) => (event: MouseEvent<HTMLButtonElement>) =>
    pressAway(event, action, () => boxRef.current);

  return (
    <div ref={boxRef} className="fill-box outline-none" tabIndex={-1}>
      <p role="status">
        {outcome && <b className="fill-outcome">{outcome}</b>}{" "}
        {unsaved && !besideForm && "Not saved yet. "}
        {differencesOf(chosen)} {chosen.note}
      </p>
      {empty.length > 0 && (
        <button
          type="button"
          className="button button-filled"
          aria-disabled={saving}
          onClick={act(() => use(empty))}
        >
          {empty.length === 1
            ? "Fill the empty field"
            : `Fill the ${empty.length} empty fields`}
        </button>
      )}
      {proposals.length > empty.length && (
        <button
          type="button"
          className="button"
          aria-disabled={saving}
          onClick={act(() => use(proposals))}
        >
          Use everything found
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
          Undo all
        </button>
      )}
    </div>
  );
}

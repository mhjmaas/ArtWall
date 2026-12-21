import { useRef, type MouseEvent } from "react";
import type { ChosenResult } from "./chosenResult";
import { pressAway } from "@/lib/pressAway";

function summaryOf({ result, proposals, tags, filled }: ChosenResult): string {
  const count = proposals.length;
  if (count > 0) {
    const values =
      count === 1 ? "one value that differs" : `${count} values that differ`;
    return `${result.source} has ${values} from yours.`;
  }
  const rest =
    tags.length > 0 ? " Its tags are under Tags, to add one at a time." : "";
  return filled
    ? `Your details now match ${result.source}.${rest}`
    : `${result.source} has nothing that differs from yours.${rest}`;
}

/** What the chosen result has, and the ways to use more than one value at once. */
export default function FillBox({ chosen }: { chosen: ChosenResult }) {
  const { proposals, use, saving } = chosen;
  const boxRef = useRef<HTMLDivElement>(null);
  const empty = proposals.filter(({ fillsEmpty }) => fillsEmpty);
  const fill =
    (filled: typeof proposals) => (event: MouseEvent<HTMLButtonElement>) =>
      pressAway(
        event,
        () => use(filled),
        () => boxRef.current,
      );

  return (
    <div ref={boxRef} className="fill-box outline-none" tabIndex={-1}>
      <p role="status">
        {summaryOf(chosen)} {chosen.note}
      </p>
      {empty.length > 0 && (
        <button
          type="button"
          className="button button-filled"
          aria-disabled={saving}
          onClick={fill(empty)}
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
          onClick={fill(proposals)}
        >
          Use everything found
        </button>
      )}
    </div>
  );
}

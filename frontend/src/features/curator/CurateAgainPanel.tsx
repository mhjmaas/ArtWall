import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";
import { useEffect, useRef, useState } from "react";
import PickRow from "@/components/PickRow";
import { asError, reasonOf } from "@/lib/requestErrors";
import type { FilterState } from "@/lib/wallState";
import { messages, type QueueWords } from "./language/queue/messages";
import OnlyTranslate from "@/features/curator/translating/OnlyTranslate";
import {
  addSelection,
  PARTS,
  requestSelection,
  type Part,
  type Selection,
} from "./queueApi";

type Words = QueueWords["again"];

/** What becomes of the works that the user checked. */
function checkedNote(
  included: boolean,
  checked: number,
  { checked: words }: Words,
): string | undefined {
  if (included) {
    return words.included;
  }
  return checked === 0 ? undefined : words.leftOut(checked);
}

/** What adding the works to the queue will do, before it is done. */
function whatHappens(
  curated: number,
  again: boolean,
  parts: Part[],
  words: Words,
): string {
  if (parts.length === 0) {
    return words.chooseParts;
  }
  if (curated === 0) {
    return words.noArt;
  }
  return again ? words.looksAgain(curated) : words.fillsIn(curated);
}

/** What there is to curate again: the works on the wall, or all art. */
export type CurateScope = "wall" | "everything";

interface CurateAgainPanelProps {
  /** The search and filters that choose the works on the wall. */
  filters: FilterState;
  filtered: boolean;
  onClose: () => void;
  /** The works wait in the queue now. */
  onAdded: () => void;
}

/**
 * Asks what the Curator is to look at in the works on the wall, or in all art, and
 * says for how many works and what may change before anything starts.
 */
export default function CurateAgainPanel({
  filters,
  filtered,
  onClose,
  onAdded,
}: CurateAgainPanelProps) {
  const { again: words } = useMessages(messages);
  const shared = useMessages(sharedMessages);
  const [selection, setSelection] = useState<Selection | null>(null);
  const [parts, setParts] = useState<Part[]>([...PARTS]);
  const [again, setAgain] = useState(false);
  const [checked, setChecked] = useState(false);
  const [problem, setProblem] = useState<{
    failed: "notCounted" | "notAdded";
    reason: Error;
  } | null>(null);
  const [adding, setAdding] = useState(false);
  const panelRef = useRef<HTMLElement>(null);

  useEffect(() => {
    panelRef.current?.focus();
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    requestSelection(filters, controller.signal).then(
      setSelection,
      (reason) => {
        if (!controller.signal.aborted) {
          setProblem({ failed: "notCounted", reason: asError(reason) });
        }
      },
    );
    return () => controller.abort();
  }, [filters]);

  const curated = selection
    ? selection.art - (checked ? 0 : selection.checked)
    : 0;
  const canAdd = selection !== null && curated > 0 && parts.length > 0;
  const add = () => {
    setAdding(true);
    setProblem(null);
    addSelection(filters, { parts, again, checked }).then(onAdded, (reason) => {
      setAdding(false);
      setProblem({ failed: "notAdded", reason: asError(reason) });
    });
  };
  const toggle = (part: Part, on: boolean) =>
    setParts((chosen) =>
      PARTS.filter((one) => (one === part ? on : chosen.includes(one))),
    );

  let heading = words.name;
  if (selection) {
    heading = filtered
      ? words.these(selection.works)
      : words.all(selection.art);
  }
  return (
    <>
      {/* Over the wall, so that a press beside the panel only closes it. */}
      <div className="menu-backdrop" onClick={onClose} />
      <section
        ref={panelRef}
        className="wall-menu label-card curate-again"
        role="dialog"
        aria-label={words.name}
        tabIndex={-1}
        data-own-keys
        onKeyDown={(event) => {
          if (event.key === "Escape") {
            event.preventDefault();
            event.stopPropagation();
            onClose();
          }
        }}
      >
        <h2>{heading}</h2>
        <OnlyTranslate
          filters={filters}
          isAlone={selection?.works === 1}
          onAdded={onAdded}
        />
        <p className="curate-again-soft">{words.whatToLookAt}</p>
        <div role="group" aria-label={words.partsName}>
          {PARTS.map((part) => (
            <PickRow
              key={part}
              {...words.parts[part]}
              checked={parts.includes(part)}
              onChange={(on) => toggle(part, on)}
            />
          ))}
        </div>
        <div className="segments" role="radiogroup" aria-label={words.how}>
          <label>
            <input
              type="radio"
              name="curate-how"
              checked={!again}
              onChange={() => setAgain(false)}
            />
            {words.onlyMissing}
          </label>
          <label>
            <input
              type="radio"
              name="curate-how"
              checked={again}
              onChange={() => setAgain(true)}
            />
            {words.everything}
          </label>
        </div>
        <PickRow
          name={words.checked.name}
          detail={checkedNote(checked, selection?.checked ?? 0, words)}
          checked={checked}
          onChange={setChecked}
        />
        <p className="curate-again-soft">{words.stays}</p>
        <p className="curate-again-what" role="status">
          {problem
            ? words[problem.failed](reasonOf(problem.reason, shared))
            : selection && whatHappens(curated, again, parts, words)}
        </p>
        <div className="curate-again-buttons">
          <button
            type="button"
            className="button button-filled"
            aria-busy={adding}
            aria-disabled={!canAdd}
            onClick={() => {
              if (canAdd && !adding) {
                add();
              }
            }}
          >
            {words.add}
          </button>
          <button type="button" className="button" onClick={onClose}>
            {shared.forms.cancel}
          </button>
        </div>
      </section>
    </>
  );
}

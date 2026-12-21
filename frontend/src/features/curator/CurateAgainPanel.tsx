import { useEffect, useRef, useState } from "react";
import { reasonOf } from "@/lib/api";
import type { FilterState } from "@/lib/wallState";
import {
  addSelection,
  PARTS,
  requestSelection,
  type Part,
  type Selection,
} from "./queueApi";
import { count, works } from "./queueWords";

const PART_NAMES: Record<Part, { name: string; detail?: string }> = {
  details: {
    name: "Details from your sources",
    detail: "Title, artist, year and description",
  },
  style: { name: "Style" },
  tags: { name: "Tags" },
  collections: { name: "Collections" },
};

const worksOfArt = (number: number) =>
  `${count(number)} ${number === 1 ? "work" : "works"} of art`;

/** What becomes of the works that the user checked. */
function checkedNote(included: boolean, checked: number): string | undefined {
  if (included) {
    return "Your own values in them still stay.";
  }
  if (checked === 0) {
    return undefined;
  }
  return `${works(checked)} ${checked === 1 ? "is" : "are"} left out.`;
}

/** What adding the works to the queue will do, before it is done. */
function whatHappens(curated: number, again: boolean, parts: Part[]): string {
  if (parts.length === 0) {
    return "Choose what the Curator should look at.";
  }
  if (curated === 0) {
    return "There is no art here to curate.";
  }
  return again
    ? `The Curator will look at ${worksOfArt(curated)} again. It replaces what came from your files, your sources, or itself, but only with something better.`
    : `The Curator will fill in what is missing in ${worksOfArt(curated)}.`;
}

function CheckMark() {
  return (
    <svg
      viewBox="0 0 12 12"
      className="size-3"
      fill="none"
      stroke="currentColor"
      strokeWidth="2.4"
      aria-hidden="true"
    >
      <path d="M1.5 6.5l3 3 6-7" />
    </svg>
  );
}

function PickRow({
  name,
  detail,
  checked,
  onChange,
}: {
  name: string;
  detail?: string;
  checked: boolean;
  onChange: (checked: boolean) => void;
}) {
  return (
    <label className="pick-row">
      <input
        type="checkbox"
        checked={checked}
        onChange={(event) => onChange(event.target.checked)}
      />
      <span className="check-box" aria-hidden="true">
        {checked && <CheckMark />}
      </span>
      <span>
        {name}
        {detail && <small>{detail}</small>}
      </span>
    </label>
  );
}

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
  const [selection, setSelection] = useState<Selection | null>(null);
  const [parts, setParts] = useState<Part[]>([...PARTS]);
  const [again, setAgain] = useState(false);
  const [checked, setChecked] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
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
          setProblem(`The works could not be counted. ${reasonOf(reason)}`);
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
      setProblem(`The works could not be added. ${reasonOf(reason)}`);
    });
  };
  const toggle = (part: Part, on: boolean) =>
    setParts((chosen) =>
      PARTS.filter((one) => (one === part ? on : chosen.includes(one))),
    );

  let heading = "Curate works";
  if (selection) {
    heading = filtered
      ? `Curate these ${works(selection.works)}`
      : `Curate all ${worksOfArt(selection.art)}`;
  }
  return (
    <>
      {/* Over the wall, so that a press beside the panel only closes it. */}
      <div className="menu-backdrop" onClick={onClose} />
      <section
        ref={panelRef}
        className="wall-menu label-card curate-again"
        role="dialog"
        aria-label="Curate works"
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
        <p className="curate-again-soft">What should the Curator look at?</p>
        <div role="group" aria-label="What to look at">
          {PARTS.map((part) => (
            <PickRow
              key={part}
              {...PART_NAMES[part]}
              checked={parts.includes(part)}
              onChange={(on) => toggle(part, on)}
            />
          ))}
        </div>
        <div className="segments" role="radiogroup" aria-label="How">
          <label>
            <input
              type="radio"
              name="curate-how"
              checked={!again}
              onChange={() => setAgain(false)}
            />
            Only what is missing
          </label>
          <label>
            <input
              type="radio"
              name="curate-how"
              checked={again}
              onChange={() => setAgain(true)}
            />
            All of it again
          </label>
        </div>
        <PickRow
          name="Also works I checked"
          detail={checkedNote(checked, selection?.checked ?? 0)}
          checked={checked}
          onChange={setChecked}
        />
        <p className="curate-again-soft">
          Only art is curated. What you filled in yourself never changes, and a
          work keeps its details when nothing better is found.
        </p>
        <p className="curate-again-what" role="status">
          {problem ?? (selection && whatHappens(curated, again, parts))}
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
            Add to the queue
          </button>
          <button type="button" className="button" onClick={onClose}>
            Cancel
          </button>
        </div>
      </section>
    </>
  );
}

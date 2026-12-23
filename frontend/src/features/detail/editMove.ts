import { flushSync } from "react-dom";
import { canMove, startMove } from "./pageMove";

// How far things go, for detail-edit.css and detail-lookup.css.
const DISTANCES = [
  "--previous-in-view",
  "--next-in-view",
  "--lookup-in-view",
  "--card-moves-across",
  "--card-grows-down",
] as const;

/** Change the page with a move, and measure it before and after for how far to go. */
function makeRoom(
  direction: "open" | "close" | "lookup-open" | "lookup-close",
  change: () => void,
  measureBefore: () => void,
  measureAfter: () => void,
): void {
  if (!canMove()) {
    change();
    return;
  }
  measureBefore();
  const changeAndMeasure = () => {
    flushSync(change);
    measureAfter();
  };
  startMove("edit", direction, changeAndMeasure, forgetDistances);
}

/**
 * Move the artwork to its place beside the form while the ones around it go off at
 * the sides and the label grows into the form, and all of it back again. What moves
 * takes no clicks until it is there. The ledge and the keyboard work at once.
 */
export function moveForEditing(open: boolean, change: () => void): void {
  let label: DOMRect | undefined;
  let form: DOMRect | undefined;
  const measureLabel = () => {
    setNeighborDistances();
    label = cardPlace();
  };
  const measureForm = () => {
    setLookupDistance();
    form = cardPlace();
  };
  const [before, after] = open
    ? [measureLabel, measureForm]
    : [measureForm, measureLabel];
  makeRoom(open ? "open" : "close", change, before, () => {
    after();
    setCardDistances(label, form);
  });
}

/**
 * Bring the lookup in from the side while the artwork and the form make room for it,
 * and take it back there. Where there is no room, it comes over the form instead.
 */
export function moveForLookup(open: boolean, change: () => void): void {
  const nothing = () => {};
  if (open) {
    makeRoom("lookup-open", change, nothing, setLookupDistance);
  } else {
    makeRoom("lookup-close", change, setLookupDistance, nothing);
  }
}

function setDistance(name: (typeof DISTANCES)[number], pixels: number) {
  document.documentElement.style.setProperty(name, `${pixels}px`);
}

function forgetDistances() {
  for (const name of DISTANCES) {
    document.documentElement.style.removeProperty(name);
  }
}

function placeOf(selector: string): DOMRect | undefined {
  return document.querySelector(selector)?.getBoundingClientRect();
}

/** Set how much of each neighbor is on the screen, to move it off. */
function setNeighborDistances() {
  const width = window.innerWidth;
  const previous = placeOf(".detail-neighbor-previous");
  const next = placeOf(".detail-neighbor-next");
  setDistance("--previous-in-view", previous?.right ?? 0);
  setDistance("--next-in-view", width - (next?.left ?? width));
}

/** Set how far the lookup is from the side where it comes in. */
function setLookupDistance() {
  const width = window.innerWidth;
  const lookup = placeOf(".lookup-panel");
  setDistance("--lookup-in-view", width - (lookup?.left ?? width));
}

/** Where the card is that detail-edit.css names: the label, the form in its place,
 * or the lookup in the form's. */
function cardPlace(): DOMRect | undefined {
  return placeOf(".detail-side > :is(.detail-label, .edit-form, .lookup-panel)");
}

/** Set how far the foot of the card moves, for the buttons under it. */
function setCardDistances(label: DOMRect | undefined, form: DOMRect | undefined) {
  const known = label && form;
  setDistance("--card-moves-across", known ? form.left - label.left : 0);
  setDistance("--card-grows-down", known ? form.bottom - label.bottom : 0);
}

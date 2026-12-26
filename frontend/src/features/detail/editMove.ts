import { flushSync } from "react-dom";
import { canMove, startMove } from "./pageMove";

// How far things go, for detail-edit.css and detail-lookup.css, and for detail-send.css
// the color around the artwork on the Frame's screen.
const MEASURES = [
  "--previous-in-view",
  "--next-in-view",
  "--lookup-in-view",
  "--card-moves-across",
  "--card-grows-down",
  "--screen-color",
] as const;

// How long the page holds still for the words on the card about a work that was added, in steps.
const NOTE_WAIT_MS = 100;
const NOTE_STEP_MS = 5;

type Direction =
  | "open"
  | "close"
  | "send-open"
  | "send-close"
  | "lookup-open"
  | "lookup-close"
  | "step"
  | "added"
  | "added-crop";

/** Change the page with a move, and measure it before and after for how far to go. */
function makeRoom(
  direction: Direction,
  change: () => void,
  measureBefore: () => void,
  measureAfter: () => void,
  /** Resolves once all that the page shows is there. */
  settled?: () => Promise<void>,
): void {
  if (!canMove()) {
    change();
    return;
  }
  measureBefore();
  const changeAndMeasure = async () => {
    flushSync(change);
    await settled?.();
    measureAfter();
  };
  startMove("edit", direction, changeAndMeasure, forgetMeasures);
}

/**
 * Move the artwork to its place beside the form while the ones around it go off at
 * the sides and the label grows into the form, and all of it back again. What moves
 * takes no clicks until it is there. The ledge and the keyboard work at once.
 */
export function moveForEditing(open: boolean, change: () => void): void {
  growCard(open, open ? "open" : "close", change);
}

/**
 * Grow the label into the panel with the mats, while the artwork's frame takes the
 * shape of the Frame's screen and the ones around it make room, and all of it back.
 */
export function moveForSending(open: boolean, change: () => void): void {
  growCard(open, open ? "send-open" : "send-close", change);
}

/**
 * Have the form of a picture that was just added become the label of its work, with the
 * buttons under it. The Frame takes the shape of the picture, which glides out of its
 * mat. A crop fills both, so it moves with its frame.
 */
export function moveForAdded(isCropped: boolean, change: () => void): void {
  growCard(false, isCropped ? "added-crop" : "added", change, addedWordsThere);
}

/** Wait for the words on the card under the label, which come after the page so that they
 * are announced. The card grows with them, and can leave the label less room. */
async function addedWordsThere(): Promise<void> {
  for (let waited = 0; waited < NOTE_WAIT_MS; waited += NOTE_STEP_MS) {
    if (document.querySelector(".added-card h2")) {
      return;
    }
    await new Promise((resolve) => window.setTimeout(resolve, NOTE_STEP_MS));
  }
}

/** Change the label into the form or the panel that takes its place, or back. */
function growCard(
  open: boolean,
  direction: Direction,
  change: () => void,
  settled?: () => Promise<void>,
): void {
  let label: DOMRect | undefined;
  let form: DOMRect | undefined;
  const measureLabel = () => {
    setNeighborDistances();
    label = cardPlace();
  };
  const measureForm = () => {
    setLookupDistance();
    setScreenColor();
    form = cardPlace();
  };
  const [before, after] = open
    ? [measureLabel, measureForm]
    : [measureForm, measureLabel];
  const measureAfter = () => {
    after();
    setCardDistances(label, form);
  };
  makeRoom(direction, change, before, measureAfter, settled);
}

/**
 * Bring the lookup in from the side while the artwork and the form make room for it,
 * and take it back there. Where there is no room, it comes over the form instead.
 */
export function moveForLookup(open: boolean, change: () => void): void {
  if (open) {
    makeRoom("lookup-open", change, nothing, setLookupDistance);
  } else {
    makeRoom("lookup-close", change, setLookupDistance, nothing);
  }
}

/**
 * Move a picture that is added to its place on the other step, while the card beside it
 * grows into the next one. The same for the list of folders in the place of the form.
 */
export function moveForStep(change: () => void): void {
  makeRoom("step", change, nothing, nothing);
}

/** There is nothing to measure. */
function nothing() {}

function setMeasure(name: (typeof MEASURES)[number], value: string) {
  document.documentElement.style.setProperty(name, value);
}

function setDistance(name: (typeof MEASURES)[number], pixels: number) {
  setMeasure(name, `${pixels}px`);
}

function forgetMeasures() {
  for (const name of MEASURES) {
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

/** Set the color of the mat, or the black without one, for the frame that has no
 * screen before or after the move. */
function setScreenColor() {
  const screen = document.querySelector(
    ":is(.detail-picture, .adding-hung) [data-screen]",
  );
  if (screen) {
    setMeasure("--screen-color", getComputedStyle(screen).backgroundColor);
  }
}

/** Where the card is that detail-edit.css names: the label, the form or the panel with
 * the mats in its place, or the lookup in the form's. */
function cardPlace(): DOMRect | undefined {
  return placeOf(
    ":is(.detail-side, .adding-work) > " +
      ":is(.detail-label, .edit-form, .send-panel, .lookup-panel)",
  );
}

/** Set how far the foot of the card moves, for the buttons under it. */
function setCardDistances(label: DOMRect | undefined, form: DOMRect | undefined) {
  const known = label && form;
  setDistance("--card-moves-across", known ? form.left - label.left : 0);
  setDistance("--card-grows-down", known ? form.bottom - label.bottom : 0);
}

import { useRef } from "react";
import { flushSync } from "react-dom";
import { canMove, startMove } from "./pageMove";

// How far things go, for detail-edit.css.
const DISTANCES = [
  "--previous-in-view",
  "--next-in-view",
  "--card-moves-across",
  "--card-grows-down",
] as const;

/**
 * Move the artwork to its place beside the form while the ones around it go off at
 * the sides and the label grows into the form, and all of it back again. What moves
 * takes no clicks until it is there. The ledge and the keyboard work at once.
 */
function moveForEditing(open: boolean, change: () => void): void {
  if (!canMove()) {
    change();
    return;
  }
  // The neighbors are only there while the form is not.
  if (open) {
    setNeighborDistances();
  }
  const before = cardPlace();
  const changeAndMeasure = () => {
    flushSync(change);
    if (!open) {
      setNeighborDistances();
    }
    const after = cardPlace();
    setCardDistances(open ? before : after, open ? after : before);
  };
  startMove("edit", open ? "open" : "close", changeAndMeasure, () => {
    for (const name of DISTANCES) {
      document.documentElement.style.removeProperty(name);
    }
  });
}

function setDistance(name: (typeof DISTANCES)[number], pixels: number) {
  document.documentElement.style.setProperty(name, `${pixels}px`);
}

/** Set how much of each neighbor is on the screen, to move it off. */
function setNeighborDistances() {
  const place = (side: string) =>
    document
      .querySelector(`.detail-neighbor-${side}`)
      ?.getBoundingClientRect();
  const width = window.innerWidth;
  setDistance("--previous-in-view", place("previous")?.right ?? 0);
  setDistance("--next-in-view", width - (place("next")?.left ?? width));
}

/** Where the card is that detail-edit.css names: the label, the form in its place,
 * or the lookup in the form's. */
function cardPlace(): DOMRect | undefined {
  return document
    .querySelector(".detail-side > :is(.detail-label, .edit-form, .lookup-panel)")
    ?.getBoundingClientRect();
}

/** Set how far the foot of the card moves, for the buttons under it. */
function setCardDistances(label: DOMRect | undefined, form: DOMRect | undefined) {
  const known = label && form;
  setDistance("--card-moves-across", known ? form.left - label.left : 0);
  setDistance("--card-grows-down", known ? form.bottom - label.bottom : 0);
}

interface EditMoveOptions {
  artworkId: string;
  editing: boolean;
  /** Another page is open over this one, so nobody would see it move. */
  covered: boolean;
  onEditingChange: (open: boolean) => void;
}

/** Open and close the form, with the artworks moving out of its way and back. */
export function useEditMove({
  artworkId,
  editing,
  covered,
  onEditingChange,
}: EditMoveOptions): (open: boolean) => void {
  const shownIdRef = useRef(artworkId);
  shownIdRef.current = artworkId;
  return (open) => {
    if (open === editing || covered) {
      onEditingChange(open);
      return;
    }
    moveForEditing(open, () => {
      // The change waits a frame, and a step to another artwork may come first.
      // The form must not open there with the details of this one.
      if (!open || shownIdRef.current === artworkId) {
        onEditingChange(open);
      }
    });
  };
}

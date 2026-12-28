import { useEffect, useLayoutEffect, useRef } from "react";

/** The part of a page with the fields that stay where they are (steady-field.css). */
const AREA = ".steady-fields";

interface Place {
  field: Element;
  /** From the start of what scrolls, so scrolling does not change it. */
  top: number;
}

/** What scrolls a field: the card beside the picture, or the page. */
function scrollerOf(field: Element): Element {
  for (let at = field.parentElement; at; at = at.parentElement) {
    if (/auto|scroll/.test(getComputedStyle(at).overflowY)) {
      return at;
    }
  }
  return document.documentElement;
}

function placeOfField(): Place | null {
  const field = document.activeElement;
  // The page itself has the focus until the user goes to a field.
  if (!field?.closest(AREA) || field.matches(AREA)) {
    return null;
  }
  const { top } = field.getBoundingClientRect();
  return { field, top: top + scrollerOf(field).scrollTop };
}

// One for the page, because a form and what stands around it can each keep the same field in
// its place.
let last: Place | null = null;
/** The area with room at its end, which goes when the form does. */
let withRoom: HTMLElement | null = null;

/** Scroll along with a field, and make room at the end where there is too little. */
function follow({ field }: Place, moved: number): void {
  const scroller = scrollerOf(field);
  const before = scroller.scrollTop;
  const most = scroller.scrollHeight - scroller.clientHeight;
  const lacking = before + moved - most;
  if (lacking > 0) {
    withRoom = field.closest<HTMLElement>(AREA);
    withRoom?.style.setProperty("--steady-room", `${Math.ceil(lacking)}px`);
  }
  scroller.scrollTop = before + moved;
}

/** Keep the field that the user is in where it is, when one of these values changes what
 * stands above it. */
export function useSteadyField(...values: unknown[]): void {
  const seenRef = useRef(values);
  useLayoutEffect(() => {
    const isOther = values.some((value, at) => value !== seenRef.current[at]);
    seenRef.current = values;
    const now = placeOfField();
    if (isOther && last && now?.field === last.field && now.top !== last.top) {
      follow(now, now.top - last.top);
    }
    if (isOther) {
      last = placeOfField();
    }
  });
  // Later, so that whoever else renders at the same time still finds the place from before.
  useEffect(() => {
    last = placeOfField();
  });
  useEffect(() => {
    const look = () => {
      last = placeOfField();
    };
    document.addEventListener("focusin", look);
    window.addEventListener("resize", look);
    return () => {
      document.removeEventListener("focusin", look);
      window.removeEventListener("resize", look);
      withRoom?.style.removeProperty("--steady-room");
      withRoom = null;
    };
  }, []);
}

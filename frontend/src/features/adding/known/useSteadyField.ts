import { useEffect, useLayoutEffect, useRef } from "react";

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
  if (!field?.closest(".adding-work") || field.matches(".adding-work")) {
    return null;
  }
  const { top } = field.getBoundingClientRect();
  return { field, top: top + scrollerOf(field).scrollTop };
}

/** Scroll along with a field, and make room at the end where there is too little. */
function follow({ field }: Place, moved: number): void {
  const scroller = scrollerOf(field);
  const before = scroller.scrollTop;
  const most = scroller.scrollHeight - scroller.clientHeight;
  const lacking = before + moved - most;
  if (lacking > 0) {
    field
      .closest<HTMLElement>(".adding-work")
      ?.style.setProperty("--steady-room", `${Math.ceil(lacking)}px`);
  }
  scroller.scrollTop = before + moved;
}

/** Keep the field that the user is in where it is, when one of these values changes what
 * stands above it. */
export function useSteadyField(...values: unknown[]): void {
  const lastRef = useRef<Place | null>(null);
  const seenRef = useRef(values);
  useLayoutEffect(() => {
    const last = lastRef.current;
    const isOther = values.some((value, at) => value !== seenRef.current[at]);
    seenRef.current = values;
    const now = placeOfField();
    if (isOther && last && now?.field === last.field && now.top !== last.top) {
      follow(now, now.top - last.top);
    }
    lastRef.current = placeOfField();
  });
  useEffect(() => {
    const look = () => {
      lastRef.current = placeOfField();
    };
    document.addEventListener("focusin", look);
    window.addEventListener("resize", look);
    return () => {
      document.removeEventListener("focusin", look);
      window.removeEventListener("resize", look);
    };
  }, []);
}

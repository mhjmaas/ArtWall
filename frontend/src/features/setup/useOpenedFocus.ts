import { useLayoutEffect, useRef, type RefObject } from "react";
import type { Travel } from "./useTravel";

const FIELDS = "input, select, textarea";

/** What led to the level or the part that was open before. */
function rowOf(before: NonNullable<Travel["before"]>): string {
  return before.level === null
    ? `[data-part="${CSS.escape(before.part ?? "")}"]`
    : `[data-level="${CSS.escape(before.level)}"]`;
}

interface OpenedFocusOptions {
  pageRef: RefObject<HTMLElement | null>;
  titleRef: RefObject<HTMLElement | null>;
  travel: Travel;
  /** What the page shows. */
  shown: string;
  /** The user came here, and did not load the page here. */
  arrived: boolean;
  startsInField: boolean;
  /** There is something to save by hand. */
  working: boolean;
  /** Counts how often the user had to stay because of a field. */
  stays: number;
}

/**
 * Give the focus to the title of what opened, or to its first field, and on the way up
 * back to the row that led there. It stays in the menu while the user goes through the
 * parts there. The page starts at its top again when it shows something deeper, and
 * otherwise stays where the browser has it.
 */
export function useOpenedFocus({
  pageRef,
  titleRef,
  travel: { from, before },
  shown,
  arrived,
  startsInField,
  working,
  stays,
}: OpenedFocusOptions): void {
  const focusTitle = () => titleRef.current?.focus({ preventScroll: true });

  useLayoutEffect(() => {
    if (arrived) {
      focusTitle();
    }
  }, []);

  useLayoutEffect(() => {
    const page = pageRef.current;
    if (!before || !page) {
      return;
    }
    if (before.wide && document.activeElement?.closest("[data-part]")) {
      return;
    }
    const row =
      from === "left" && page.querySelector<HTMLElement>(rowOf(before));
    if (row) {
      row.focus();
      return;
    }
    if (!before.wide) {
      window.scrollTo(0, 0);
    }
    const field = startsInField
      ? page.querySelector<HTMLElement>(`.setup-panel :is(${FIELDS})`)
      : null;
    // It is at the top, so nothing has to scroll for it, also while it moves in.
    if (field) {
      field.focus({ preventScroll: true });
    } else {
      focusTitle();
    }
  }, [shown]);

  const workedRef = useRef(working);
  useLayoutEffect(() => {
    const finished = workedRef.current && !working;
    workedRef.current = working;
    if (finished && document.activeElement === document.body) {
      // The button that finished the work went away with it.
      focusTitle();
    }
  }, [working]);

  useLayoutEffect(() => {
    if (stays > 0) {
      pageRef.current
        ?.querySelector<HTMLElement>(".setup-panel [aria-invalid='true']")
        ?.focus();
    }
  }, [stays]);
}

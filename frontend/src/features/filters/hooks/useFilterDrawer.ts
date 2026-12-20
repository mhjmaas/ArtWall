import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { flushSync } from "react-dom";
import { initialDrawerView, type DrawerView } from "@/features/filters/lib/drawerView";
import { useMediaQuery } from "@/hooks/useMediaQuery";

// As in drawer.css. A low window has no room for the wall above the drawer.
const NARROW = "(width < 40rem)";
const SHEET = "(width < 40rem) or (height < 40rem)";

export type FilterDrawerControls = ReturnType<typeof useFilterDrawer>;

interface DrawerState {
  open: boolean;
  /** Whether there are words to look for. */
  hasWords: boolean;
  onOpen: (covering: boolean) => void;
  onClose: () => void;
}

/** What the filter drawer shows, and where the keyboard goes with it. */
export function useFilterDrawer({
  open,
  hasWords,
  onOpen,
  onClose,
}: DrawerState) {
  const [view, setView] = useState<DrawerView>(initialDrawerView);
  const sheet = useMediaQuery(SHEET);
  const narrow = useMediaQuery(NARROW);
  const touch = useMediaQuery("(pointer: coarse)");
  const headerRef = useRef<HTMLElement>(null);
  const drawerRef = useRef<HTMLElement>(null);
  const searchRef = useRef<HTMLInputElement>(null);
  // The Filters button, or the one that closes the drawer again.
  const drawerButtonRef = useRef<HTMLButtonElement>(null);

  const changeView = (change: Partial<DrawerView>) =>
    setView((before) => ({ ...before, ...change }));
  if (!hasWords && view.wordsTab) {
    // The next words start again with everything that matches them.
    changeView({ wordsTab: null });
  }

  const focusStart = () => {
    if (sheet || touch) {
      // Focusing the field would bring up a keyboard over the options.
      drawerRef.current?.focus();
    } else {
      searchRef.current?.focus();
    }
  };
  const openWith = (allFilters: boolean) => {
    flushSync(() => {
      onOpen(sheet);
      changeView({ allFilters });
    });
    focusStart();
  };

  const wasOpenRef = useRef(open);
  useLayoutEffect(() => {
    const closed = wasOpenRef.current && !open;
    wasOpenRef.current = open;
    const inside =
      document.activeElement === document.body ||
      headerRef.current?.contains(document.activeElement);
    if (closed && inside) {
      drawerButtonRef.current?.focus();
    }
  }, [open]);

  const onCloseRef = useRef(onClose);
  onCloseRef.current = onClose;
  useEffect(() => {
    if (!open) {
      return;
    }
    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key === "Escape" && !event.defaultPrevented) {
        // By itself, a search field would also lose its words.
        event.preventDefault();
        onCloseRef.current();
      }
    };
    window.addEventListener("keydown", closeOnEscape);
    return () => window.removeEventListener("keydown", closeOnEscape);
  }, [open]);

  return {
    open,
    view,
    changeView,
    sheet,
    narrow,
    headerRef,
    drawerRef,
    searchRef,
    drawerButtonRef,
    openForSearch: () => onOpen(sheet),
    openToChoose: () => openWith(false),
    toggleAllFilters: () => openWith(!open || !view.allFilters),
    close: () => onClose(),
    focusStart,
    focusOptions: () =>
      drawerRef.current
        ?.querySelector<HTMLElement>(
          ":is(.option-list, .match-rows) [tabindex='0']",
        )
        ?.focus(),
  };
}

import { useEffect, useRef, type KeyboardEvent } from "react";
import { messages } from "@/features/filters/messages";
import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";
import type { FilterKind } from "@/features/filters/lib/filterChoices";

/** While there are words to look for, what they find has a tab of its own. */
export type TabId = FilterKind | "matches";

export interface TabSummary {
  id: TabId;
  /** How many options it has. */
  count: number;
}

interface DrawerTabsProps {
  /** The drawer, whose panel these control. */
  id: string;
  tabs: TabSummary[];
  current: TabId;
  narrow: boolean;
  onOpen: (tab: TabId) => void;
}

const STEPS: Record<string, number> = {
  ArrowDown: 1,
  ArrowRight: 1,
  ArrowUp: -1,
  ArrowLeft: -1,
};

/** One tab for each kind of filter. They are one stop for the Tab key. */
export default function DrawerTabs({
  id,
  tabs,
  current,
  narrow,
  onOpen,
}: DrawerTabsProps) {
  const { tabs: words } = useMessages(messages);
  const { number } = useMessages(sharedMessages);
  const currentRef = useRef<HTMLButtonElement>(null);
  // The row of tabs on a narrow screen goes on beyond its edge, and other words take
  // other room.
  useEffect(() => {
    currentRef.current?.scrollIntoView({ block: "nearest", inline: "nearest" });
  }, [current, narrow, words]);

  const moveTab = (event: KeyboardEvent<HTMLElement>) => {
    const step = STEPS[event.key];
    if (!step) {
      return;
    }
    event.preventDefault();
    const index = tabs.findIndex((tab) => tab.id === current) + step;
    const next = tabs[(index + tabs.length) % tabs.length].id;
    onOpen(next);
    event.currentTarget.querySelector<HTMLElement>(`#${id}-${next}`)?.focus();
  };

  return (
    <div
      role="tablist"
      aria-label={words.name}
      aria-orientation={narrow ? "horizontal" : "vertical"}
      className="drawer-tabs"
      onKeyDown={moveTab}
    >
      {tabs.map((tab) => (
        <button
          key={tab.id}
          ref={tab.id === current ? currentRef : undefined}
          id={`${id}-${tab.id}`}
          type="button"
          role="tab"
          className="drawer-tab"
          aria-selected={tab.id === current}
          aria-controls={`${id}-panel`}
          tabIndex={tab.id === current ? 0 : -1}
          onClick={() => onOpen(tab.id)}
        >
          {words.names[tab.id]}
          <span>{number(tab.count)}</span>
        </button>
      ))}
    </div>
  );
}

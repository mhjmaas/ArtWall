import type { Ref } from "react";
import { useMessages } from "@/hooks/useMessages";
import type { ListEntry, ListName } from "./api";
import { messages } from "./messages";

interface SameNamesProps {
  list: ListName;
  older: ListEntry;
  newer: ListEntry;
  /** A change is being saved, so what stands here may be answered already. */
  busy: boolean;
  /** Let the newer one go on as the older one. */
  onCombine: () => void;
  onKeepBoth: () => void;
  ref: Ref<HTMLDivElement>;
}

/** Suggests to combine two entries that show the same name, until the user decides. */
export default function SameNames({
  list,
  older,
  newer,
  busy,
  onCombine,
  onKeepBoth,
  ref,
}: SameNamesProps) {
  const words = useMessages(messages).sameName;
  const title = words.title[list];
  const [starter, yours] = older.from_starter_list
    ? [older, newer]
    : [newer, older];
  const isStarterBesideYours =
    older.from_starter_list !== newer.from_starter_list;
  const button = (label: string, onClick: () => void) => (
    <button
      type="button"
      className="text-link"
      aria-disabled={busy || undefined}
      onClick={() => {
        if (!busy) {
          onClick();
        }
      }}
    >
      {label}
    </button>
  );
  return (
    <div
      ref={ref}
      className="list-note same-names" role="group"
      aria-label={title}
      tabIndex={-1}
    >
      <p>
        <b>{title}</b>{" "}
        {isStarterBesideYours
          ? words.yoursAndStarter(older.name, yours.count, starter.count)
          : words.olderAndNewer(older.name, older.count, newer.count)}
      </p>
      {button(words.combine, onCombine)}
      {button(words.keepBoth, onKeepBoth)}
    </div>
  );
}

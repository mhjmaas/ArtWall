import { useRef, useState, type KeyboardEvent, type ReactNode } from "react";
import { messages } from "@/features/filters/messages";
import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";

/** How many matches of one kind there is room for. */
export const MATCH_LIMIT = 7;

/** What a row needs for the keyboard to reach it. */
export interface RowFocus {
  tabIndex: number;
  onFocus: () => void;
}

export interface MatchColumn {
  title: string;
  /** How many there are, of which only the first are rows. Left out when the
   * rows are all of them. */
  total?: number;
  rows: { id: string; content: (focus: RowFocus) => ReactNode }[];
  /** Go on to all of them. */
  onShowAll?: () => void;
  /** Names the way there. */
  showAll?: string;
  /** Takes more room than the others. */
  wide?: boolean;
  /** Says why there are no rows. */
  error?: ReactNode;
}

/**
 * The matches of every kind, side by side or below each other. Together they are
 * one stop for Tab, and the arrow keys move between them.
 */
export default function MatchList({ columns }: { columns: MatchColumn[] }) {
  const listRef = useRef<HTMLDivElement>(null);
  const [activeId, setActiveId] = useState<string>();
  const grid = columns
    .map(({ rows }) => rows.map(({ id }) => id))
    .filter((ids) => ids.length > 0);
  const all = grid.flat();
  const active = activeId && all.includes(activeId) ? activeId : all[0];

  const handleKey = (event: KeyboardEvent) => {
    const index = all.indexOf(active);
    const column = grid.findIndex((ids) => ids.includes(active));
    const beside = (ids: string[] = []) =>
      ids[Math.min(grid[column].indexOf(active), ids.length - 1)];
    const targets: Record<string, () => string | undefined> = {
      ArrowDown: () => all[index + 1],
      ArrowUp: () => all[index - 1],
      ArrowRight: () => beside(grid[column + 1]),
      ArrowLeft: () => beside(grid[column - 1]),
      Home: () => all[0],
      End: () => all.at(-1),
    };
    const find = targets[event.key];
    const modified = event.altKey || event.ctrlKey || event.metaKey;
    const onRow =
      event.target instanceof Element && event.target.closest("[data-match]");
    if (find && onRow && !modified) {
      event.preventDefault();
      listRef.current
        ?.querySelector<HTMLElement>(
          `[data-match="${CSS.escape(find() ?? active)}"] :is(a, input)`,
        )
        ?.focus();
    }
  };

  return (
    <div ref={listRef} className="match-columns" onKeyDown={handleKey}>
      {columns.map(({ title, total, rows, onShowAll, showAll, wide, error }) => (
        <section
          key={title}
          className="match-column"
          data-wide={wide || undefined}
        >
          <header className="match-heading">
            <h3>{title}</h3>
            {total !== undefined && (
              <MatchTotal
                name={showAll}
                total={total}
                shown={rows.length}
                onShowAll={onShowAll}
              />
            )}
          </header>
          {error}
          <ul role="list" aria-label={title} className="match-rows">
            {rows.map(({ id, content }) => (
              <li key={id} className="option" data-match={id}>
                {content({
                  tabIndex: id === active ? 0 : -1,
                  onFocus: () => setActiveId(id),
                })}
              </li>
            ))}
          </ul>
        </section>
      ))}
    </div>
  );
}

interface MatchTotalProps {
  /** What the way to all of them is called. */
  name?: string;
  total: number;
  shown: number;
  onShowAll?: () => void;
}

/** How many a column has, which leads to all of them when they do not fit. */
function MatchTotal({ name, total, shown, onShowAll }: MatchTotalProps) {
  const { matches } = useMessages(messages);
  const { number } = useMessages(sharedMessages);
  return total > shown && onShowAll ? (
    <button
      type="button"
      className="text-link"
      aria-label={name}
      onClick={onShowAll}
    >
      {matches.all(total)}
    </button>
  ) : (
    <span>{number(total)}</span>
  );
}

/** Finding the entries of the suggestion that the server did not accept. */

import type { Refusal } from "@/lib/requestErrors";
import { byList, LIST_NAMES, type ListName } from "@/features/lists/api";
import type { ReviewedEntry } from "./ProposalRow";

type Rows = Record<ListName, ReviewedEntry[]>;
type RefusedOfRow = ReviewedEntry["refused"];

interface RefusedRows {
  refused: ReadonlyMap<ReviewedEntry, RefusedOfRow>;
  first: { list: ListName; id: string };
}

/** Tell what is wrong with each entry. Null when nothing is about an entry. The server
 * got only those that the user keeps, and tells them by their number. */
export function refusedRows(refused: Refusal[], rows: Rows): RefusedRows | null {
  const found = new Map<ReviewedEntry, RefusedOfRow>();
  let first: RefusedRows["first"] | null = null;
  for (const list of LIST_NAMES) {
    const kept = rows[list].filter(({ keep }) => keep);
    for (const { place, told } of refused) {
      const [, inList, number, field] = place;
      const row =
        inList === list && typeof number === "number" ? kept[number] : undefined;
      if (row && typeof field === "string") {
        found.set(row, { ...found.get(row), [field]: told });
        first ??= { list, id: row.id };
      }
    }
  }
  return first && { refused: found, first };
}

/** Mark the entries, but for those that changed since. */
export const markedRows = (
  rows: Rows,
  refused: RefusedRows["refused"],
): Rows =>
  byList((list) =>
    rows[list].map((row) => {
      const wrong = refused.get(row);
      return wrong ? { ...row, refused: wrong } : row;
    }),
  );

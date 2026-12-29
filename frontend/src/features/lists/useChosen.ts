import { useState } from "react";
import type { ListEntry, ListName } from "./api";

/** The entry that is chosen in each list: the first one until a user chooses. */
export function useChosen() {
  const [chosen, setChosen] = useState<Partial<Record<ListName, number>>>({});
  return {
    of: (list: ListName, entries: ListEntry[]): ListEntry | undefined =>
      entries.find(({ id }) => id === chosen[list]) ?? entries[0],
    choose: (list: ListName, { id }: ListEntry) =>
      setChosen((latest) => ({ ...latest, [list]: id })),
    /** Stay with an entry at its new place, or with the one that it goes on as, unless
     * the user chose another. */
    follow: (list: ListName, from: ListEntry, now: ListEntry) =>
      setChosen((latest) =>
        latest[list] === undefined || latest[list] === from.id
          ? { ...latest, [list]: now.id }
          : latest,
      ),
  };
}

export type ChosenEntries = ReturnType<typeof useChosen>;

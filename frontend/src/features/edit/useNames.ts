import { useMemo, useState } from "react";
import { useFilterOptions } from "@/hooks/useFilterOptions";
import { RequestError } from "@/lib/requestErrors";
import { nameKey } from "@/lib/searchText";
import { addStyle } from "./api";
import type { KnownNames } from "./editRules";
import { knownNames } from "./editSession";

/** The names to choose from in the form. */
export interface Names {
  known: KnownNames;
  loaded: boolean;
  /** There is nothing to choose from, because it could not be loaded. */
  failed: boolean;
  retry: () => void;
  /** Add a style to the list. Fails when it could not join. */
  addStyle: (name: string) => Promise<void>;
}

/** Load the names while the form is open, and again for another snapshot. */
export function useNames(open: boolean, snapshot: number | null): Names {
  const loadedNames = useFilterOptions(open, snapshot);
  // Until the options of the next snapshot have them.
  const [addedStyles, setAddedStyles] = useState<string[]>([]);
  const known = useMemo(() => {
    const lists = knownNames(loadedNames);
    const { styles } = lists;
    const listed = new Set(styles.names.map(nameKey));
    const added = addedStyles.filter((style) => !listed.has(nameKey(style)));
    return {
      ...lists,
      styles: { ...styles, names: [...styles.names, ...added] },
    };
  }, [loadedNames.options, addedStyles]);
  return {
    known,
    loaded: loadedNames.options !== null,
    failed: loadedNames.error !== null,
    retry: loadedNames.reload,
    addStyle: async (name) => {
      try {
        await addStyle(name);
      } catch (error: unknown) {
        // Someone else added it meanwhile, which is as good.
        if (!(error instanceof RequestError && error.status === 409)) {
          throw error;
        }
      }
      // It is in the list either way, until the options of the next snapshot have it.
      setAddedStyles((styles) => [...styles, name]);
    },
  };
}

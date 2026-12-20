import { useLayoutEffect, useState } from "react";
import type { AnchorCheck } from "@/lib/wallState";

const GONE = "The artwork you had open is no longer in your art folder.";
const UNMATCHED =
  "The artwork you had open no longer matches the search and filters.";

interface DetailCheckOptions {
  check: AnchorCheck | null;
  /** The Artwork ID of the detail page, if it is open. */
  shownId: string | null | undefined;
  /** Its details are being edited, so it stays open for as long as that takes. */
  editing: boolean;
  /** The last artwork that was edited here. */
  editedId: string | null;
  /** The same artwork has another Artwork ID now. */
  onFollow: (artworkId: string) => void;
  /** The artwork is not where it was any more, for this reason. */
  onLeave: (reason: string) => void;
}

/**
 * Keep the detail page open with a new catalog snapshot only while its artwork is
 * there. One outside the Active result set, opened by its address, edited here, or
 * not a Favorite any more, only has to exist. Return whether it is missing while
 * its details are being edited.
 */
export function useDetailCheck({
  check,
  shownId,
  editing,
  editedId,
  onFollow,
  onLeave,
}: DetailCheckOptions): boolean {
  const [missingId, setMissingId] = useState<string | null>(null);

  useLayoutEffect(() => {
    if (!check || check.artworkId !== shownId) {
      return;
    }
    const { currentId, left, newSnapshot } = check;
    const gone = newSnapshot && currentId === null;
    setMissingId(currentId === null && editing ? shownId : null);
    if (gone) {
      if (!editing) {
        onLeave(GONE);
      }
    } else if (newSnapshot && left && shownId !== editedId) {
      onLeave(UNMATCHED);
    } else if (currentId !== null && currentId !== shownId) {
      onFollow(currentId);
    }
    // Only once for each check, whatever the user goes on to.
  }, [check]);

  const missing = missingId !== null && missingId === shownId;
  useLayoutEffect(() => {
    if (missing && !editing) {
      setMissingId(null);
      onLeave(GONE);
    }
  }, [missing, editing]);
  return missing;
}

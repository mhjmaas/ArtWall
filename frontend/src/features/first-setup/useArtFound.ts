import { useEffect, useState } from "react";
import { requestAddedTo } from "./api";
import type { FirstScan } from "./useFirstScan";

/** What there is to set up, which the step with the folders and the last one tell about. */
export type ArtFound =
  /** The first scan goes on. */
  | { is: "scanning" }
  | { is: "nothing" }
  /** The only picture was added in Artwall, to a folder or to the art root itself, whose
   * path is empty. */
  | { is: "first-picture"; folder: string }
  | { is: "art" };

/** Tell what art was found, and follow it. Null until that is known. */
export function useArtFound(scan: FirstScan | null): ArtFound | null {
  const [asked, setAsked] = useState<{
    snapshot: number | null;
    folder: string | null;
  } | null>(null);
  const [last, setLast] = useState<ArtFound | null>(null);
  const isOnly = scan?.count === 1;
  const snapshot = scan?.snapshot ?? null;
  useEffect(() => {
    if (!isOnly) {
      return;
    }
    const controller = new AbortController();
    const tell = (folder: string | null) => {
      if (!controller.signal.aborted) {
        setAsked({ snapshot, folder });
      }
    };
    // Without an answer, it is art like any other.
    requestAddedTo(controller.signal).then(tell, () => tell(null));
    return () => controller.abort();
  }, [isOnly, snapshot]);

  let found: ArtFound | null = null;
  if (scan?.running) {
    found = { is: "scanning" };
  } else if (scan?.isEmpty) {
    found = { is: "nothing" };
  } else if (scan && !isOnly) {
    found = { is: "art" };
  } else if (asked && asked.snapshot === snapshot) {
    found =
      asked.folder === null
        ? { is: "art" }
        : { is: "first-picture", folder: asked.folder };
  }
  if (found && !isSame(found, last)) {
    setLast(found);
  }
  // What was there before stays until the server tells of the only picture.
  return found ?? last;
}

const isSame = (one: ArtFound, other: ArtFound | null) =>
  JSON.stringify(one) === JSON.stringify(other);

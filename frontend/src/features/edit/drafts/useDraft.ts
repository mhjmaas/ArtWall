import { useEffect, useRef, useState } from "react";
import type { CompleteArtwork } from "@/lib/completeArtwork";
import {
  dropDraft,
  findDraft,
  findFormerDraft,
  forgetDraft,
  keepDraft,
  missesTakenOff,
  resumeDraft,
  type StoredDraft,
} from "./drafts";
import { NO_NAMES, reviewDraft } from "@/features/edit/editRules";
import type { Resumed, Session } from "@/features/edit/editSession";
import { startOf } from "@/features/edit/formStart";
import type { FormValues } from "@/features/edit/found/foundValues";
import type { DetailsForm } from "@/features/edit/useDetailsForm";

/** Edits from before that were never saved. */
export interface DraftOffer {
  /** The number of changes. */
  count: number;
  goOn: () => void;
  drop: () => void;
}

type Names = Pick<DetailsForm, "known" | "namesLoaded" | "namesFailed">;

interface Drafts {
  offer: DraftOffer | null;
  /** Look whether the form that opens has edits from before. */
  lookFor: (artwork: CompleteArtwork) => void;
  forget: (artwork: CompleteArtwork) => void;
}

/** Keep what is in the open form while it is not saved, and offer it again. */
export function useDraft(
  /** The artwork as it was when the form opened. */
  original: CompleteArtwork | null,
  session: Session | null,
  changes: number,
  /** The names to choose from in the form, by which a draft from before a switch to
   * another language finds what it was about. */
  names: Names | null,
  onResume: (resumed: Resumed) => void,
): Drafts {
  const [found, setFound] = useState<StoredDraft | null>(null);
  // Whether the stored draft is of this form, and not one from before.
  const mineRef = useRef(false);
  // The form for which a draft is looked for.
  const lookupRef = useRef<object | null>(null);

  const waiting = session !== null && found !== null;
  const { before, draft, fills } = session ?? {};
  useEffect(() => {
    if (waiting || !original || !before || !draft || !fills) {
      return;
    }
    if (changes > 0) {
      keepDraft(original, before, { draft, fills });
      mineRef.current = true;
    } else if (mineRef.current) {
      forgetDraft(original);
      mineRef.current = false;
    }
  }, [waiting, original, before, draft, fills, changes]);

  // The question comes with the form, and not after a slow answer, unless the draft
  // needs the names. Without them, it still counts by its own.
  const ready = names !== null && (names.namesLoaded || names.namesFailed);
  const resumed =
    names && original && found && (ready || !missesTakenOff(original, found))
      ? resumeDraft(original, found, names.known)
      : null;
  const count = original && resumed ? changesIn(original, resumed) : 0;
  const isDone = ready && resumed !== null && count === 0;
  useEffect(() => {
    if (isDone && found) {
      if (names?.namesLoaded) {
        // Somebody else made the same changes.
        dropDraft(found);
      }
      setFound(null);
    }
  }, [isDone]);

  return {
    offer: resumed && found && count > 0
      ? {
          count,
          goOn: () => {
            // It is kept again under the ID that the artwork has now.
            dropDraft(found);
            mineRef.current = true;
            setFound(null);
            onResume(resumed);
          },
          drop: () => {
            dropDraft(found);
            setFound(null);
          },
        }
      : null,
    lookFor: (artwork) => {
      mineRef.current = false;
      const lookup = {};
      lookupRef.current = lookup;
      setFound(null);
      const stored = findDraft(artwork);
      if (stored) {
        setFound(stored);
        return;
      }
      void findFormerDraft(artwork).then((former) => {
        // Unless the user went on without it.
        if (former && lookupRef.current === lookup && !mineRef.current) {
          setFound(former);
        }
      });
    },
    forget: (artwork) => {
      forgetDraft(artwork);
      mineRef.current = false;
    },
  };
}

function changesIn(artwork: CompleteArtwork, values: FormValues): number {
  return reviewDraft(startOf(artwork), values, NO_NAMES).changed.size;
}

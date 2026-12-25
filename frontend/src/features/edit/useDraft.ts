import { useEffect, useRef, useState } from "react";
import type { CompleteArtwork } from "@/lib/completeArtwork";
import {
  dropDraft,
  findDraft,
  findFormerDraft,
  forgetDraft,
  keepDraft,
  resumeDraft,
  type StoredDraft,
} from "./drafts";
import { reviewDraft } from "./editRules";
import type { Resumed, Session } from "./editSession";
import { startOf } from "./formStart";
import type { FormValues } from "./foundValues";

/** Edits from before that were never saved. */
export interface DraftOffer {
  /** The number of changes. */
  count: number;
  goOn: () => void;
  drop: () => void;
}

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

  const resumed = original && found && resumeDraft(original, found);
  return {
    offer: resumed
      ? {
          count: changesIn(original, resumed),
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
      const offer = (stored: StoredDraft) => {
        if (changesIn(artwork, resumeDraft(artwork, stored)) > 0) {
          setFound(stored);
        } else {
          // Somebody else made the same changes.
          dropDraft(stored);
        }
      };
      setFound(null);
      const stored = findDraft(artwork);
      if (stored) {
        offer(stored);
        return;
      }
      void findFormerDraft(artwork).then((former) => {
        // Unless the user went on without it.
        if (former && lookupRef.current === lookup && !mineRef.current) {
          offer(former);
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
  const known = { artists: [], styles: [], tags: [], collections: [] };
  return reviewDraft(startOf(artwork), values, known).changed.size;
}

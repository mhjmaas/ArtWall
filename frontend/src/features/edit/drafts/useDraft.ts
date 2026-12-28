import { useEffect, useRef, useState } from "react";
import type { CompleteArtwork } from "@/lib/completeArtwork";
import type { Language } from "@/lib/language/language";
import {
  dropDraft,
  findDraft,
  findFormerDraft,
  forgetDraft,
  keepDraft,
  missesTakenOff,
  requestIn,
  resumeDraft,
  type StoredDraft,
} from "./drafts";
import { NO_NAMES, reviewDraft } from "@/features/edit/editRules";
import type { ResumedForm, Session } from "@/features/edit/editSession";
import { startOf } from "@/features/edit/formStart";
import type { FormValues } from "@/features/edit/found/foundValues";
import type { DetailsForm } from "@/features/edit/useDetailsForm";

/** Edits from before that were never saved. */
export interface DraftOffer {
  /** The number of changes. */
  count: number;
  /** That in which they were typed. */
  language: Language;
  goOn: () => void;
  drop: () => void;
}

/** A stored draft, with the artwork that a form in its language starts from. */
interface FoundDraft {
  draft: StoredDraft;
  /** Null until the server told it, when that is another language than the one that the
   * page has the artwork in. */
  artwork: CompleteArtwork | null;
}

type Names = Pick<DetailsForm, "known" | "namesLoaded" | "namesFailed">;

interface Drafts {
  offer: DraftOffer | null;
  /** Look whether the form that opens, in this language, has edits from before. */
  lookFor: (artwork: CompleteArtwork, language: Language) => void;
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
  onResume: (resumed: ResumedForm) => void,
): Drafts {
  const [found, setFound] = useState<FoundDraft | null>(null);
  // Whether the stored draft is of this form, and not one from before.
  const mineRef = useRef(false);
  // The form for which a draft is looked for.
  const lookupRef = useRef<object | null>(null);

  const waiting = session !== null && found !== null;
  const { before, draft, fills, language, sameArtist = null } = session ?? {};
  useEffect(() => {
    if (waiting || !original || !before || !draft || !fills || !language) {
      return;
    }
    if (changes > 0) {
      keepDraft(original, before, { draft, fills, sameArtist }, language);
      mineRef.current = true;
    } else if (mineRef.current) {
      forgetDraft(original);
      mineRef.current = false;
    }
  }, [waiting, original, before, draft, fills, language, sameArtist, changes]);

  // The question comes with the form, and not after a slow answer, unless the draft
  // needs one. Without the names, it still counts by its own.
  const ready = names !== null && (names.namesLoaded || names.namesFailed);
  const { draft: stored, artwork } = found ?? {};
  const resumed =
    names &&
    original &&
    stored &&
    artwork &&
    (ready || !missesTakenOff(artwork, stored))
      ? resumeDraft(artwork, stored, names.known)
      : null;
  const count = artwork && resumed ? changesIn(artwork, resumed) : 0;
  const isDone = ready && resumed !== null && count === 0;
  useEffect(() => {
    if (isDone && stored) {
      if (names?.namesLoaded) {
        // Somebody else made the same changes.
        dropDraft(stored);
      }
      setFound(null);
    }
  }, [isDone]);

  return {
    offer:
      resumed && stored && artwork && count > 0
        ? {
            count,
            language: stored.language,
            goOn: () => {
              // It is kept again under the ID that the artwork has now.
              dropDraft(stored);
              mineRef.current = true;
              setFound(null);
              onResume({
                ...resumed,
                language: stored.language,
                start: startOf(artwork),
              });
            },
            drop: () => {
              dropDraft(stored);
              setFound(null);
            },
          }
        : null,
    lookFor: (now, shownIn) => {
      mineRef.current = false;
      const lookup = {};
      lookupRef.current = lookup;
      setFound(null);
      const offer = (draft: StoredDraft) => {
        if (draft.language === shownIn) {
          setFound({ draft, artwork: now });
          return;
        }
        setFound({ draft, artwork: null });
        const tell = (inItsLanguage: CompleteArtwork) => {
          if (lookupRef.current === lookup) {
            setFound(
              (latest) => latest && { ...latest, artwork: inItsLanguage },
            );
          }
        };
        // Without an answer, the user goes on from what shows, and only what they
        // changed is saved in the language of the draft.
        requestIn(draft.language, now).then(tell, () => tell(now));
      };
      const own = findDraft(now);
      if (own) {
        offer(own);
        return;
      }
      void findFormerDraft(now).then((former) => {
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
  return reviewDraft(startOf(artwork), values, NO_NAMES).changed.size;
}

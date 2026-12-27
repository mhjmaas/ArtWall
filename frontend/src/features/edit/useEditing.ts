import { useState } from "react";
import { useUnsavedGuard, type UnsavedGuard } from "@/hooks/useUnsavedGuard";
import { type Artwork } from "@/lib/api";
import { errorMessage, RequestError } from "@/lib/requestErrors";
import type { CompleteArtwork } from "@/lib/completeArtwork";
import { saveDetails } from "./api";
import { startOf } from "./formStart";
import { useDetailsForm, type DetailsForm } from "./useDetailsForm";
import { useDraft, type DraftOffer } from "./useDraft";

const TIMEOUT_MS = 45_000;
const GONE =
  "This artwork is no longer in your art folder, so its details cannot be saved.";

/** The form with the details of an artwork. */
export interface EditForm extends DetailsForm {
  /** The artwork as it was when the form opened. */
  original: CompleteArtwork;
  /** Edits from before, until the user decides about them. */
  offer: DraftOffer | null;
  guard: UnsavedGuard;
}

export interface Editing {
  /** Null while the label is shown. */
  form: EditForm | null;
  /** Counts how often saving was held up by a field that is not right. */
  stops: number;
  /** Null until everything about the artwork is known. */
  start: (() => void) | null;
  savedMessage: string | null;
  forgetSaved: () => void;
}

interface EditingOptions {
  artworkId: string;
  artwork: Artwork | CompleteArtwork | null;
  snapshot: number | null;
  open: boolean;
  /** The artwork has gone from the catalog meanwhile. */
  missing: boolean;
  onOpenChange: (open: boolean) => void;
  /** Saved, also when the user has left the form meanwhile. */
  onSaved: (artwork: CompleteArtwork) => void;
  /** The artwork in the form has another Artwork ID now. */
  onFollow: (artworkId: string) => void;
}

function saveProblem(error: unknown): string {
  if (error instanceof RequestError && error.status === 404) {
    return GONE;
  }
  const reason =
    error instanceof RequestError ? error.reason : errorMessage(error);
  return `The details could not be saved. Try again. ${reason ?? errorMessage(error)}`;
}

/**
 * Edit the details of an artwork. What was typed stays until it is saved or the user
 * drops it, whatever happens to the artwork or the connection meanwhile. Only the
 * fields that differ are saved, so that two people can edit the same artwork.
 */
export function useEditing({
  artworkId,
  artwork,
  snapshot,
  open,
  missing,
  onOpenChange,
  onSaved,
  onFollow,
}: EditingOptions): Editing {
  const [opened, setOpened] = useState<CompleteArtwork | null>(null);
  const [savedId, setSavedId] = useState<string | null>(null);
  const close = () => onOpenChange(false);
  const { form, session, stops, begin, resume } = useDetailsForm({
    open,
    snapshot,
    savesUnchanged: false,
    save: ({ changes, found }) =>
      saveDetails(artworkId, changes, found, AbortSignal.timeout(TIMEOUT_MS)),
    onSaved: (saved: CompleteArtwork, stillOpen) => {
      forgetDraft();
      onSaved(saved);
      if (stillOpen) {
        setSavedId(saved.id);
        if (saved.id !== artworkId) {
          onFollow(saved.id);
        }
        close();
      }
    },
    problemOf: saveProblem,
  });
  const original = session && opened;
  const changes = form?.review.changed.size ?? 0;
  const guard = useUnsavedGuard(changes > 0, close, {
    // The question is about the form, so that comes back into view.
    onAsk: () => onOpenChange(true),
  });
  const drafts = useDraft(original, session, changes, resume);
  const forgetDraft = () => {
    if (original) {
      drafts.forget(original);
    }
  };

  const complete = artwork && "origins" in artwork ? artwork : null;
  return {
    form: form &&
      original && {
        ...form,
        original,
        error: form.error ?? (missing ? GONE : null),
        offer: drafts.offer,
        guard: {
          ...guard,
          // What is being saved can no longer be taken back.
          requestLeave: () => form.saving || guard.requestLeave(),
          requestInstead: (action) =>
            form.saving || guard.requestInstead(action),
          discard: () => {
            forgetDraft();
            guard.discard();
          },
        },
      },
    stops,
    start:
      complete &&
      (() => {
        setOpened(complete);
        begin(startOf(complete));
        drafts.lookFor(complete);
        setSavedId(null);
        onOpenChange(true);
      }),
    savedMessage: !open && savedId === artworkId ? "Details saved." : null,
    forgetSaved: () => setSavedId(null),
  };
}

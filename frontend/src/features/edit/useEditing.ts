import { useState } from "react";
import { useUnsavedGuard, type UnsavedGuard } from "@/hooks/useUnsavedGuard";
import { useLanguage } from "@/hooks/useLanguage";
import { useMessages } from "@/hooks/useMessages";
import { type Artwork } from "@/lib/api";
import { sharedMessages, type SharedMessages } from "@/lib/language/messages";
import { reasonOf, RequestError } from "@/lib/requestErrors";
import type { CompleteArtwork } from "@/lib/completeArtwork";
import { saveDetails, type SavedDetails } from "./api";
import { startOf } from "./formStart";
import { messages, type EditWords } from "./messages";
import { useDetailsForm, type DetailsForm } from "./useDetailsForm";
import { useDraft, type DraftOffer } from "@/features/edit/drafts/useDraft";

const TIMEOUT_MS = 45_000;

/** The form with the details of an artwork. */
export interface EditForm extends DetailsForm {
  /** The artwork as it was when the form opened. */
  original: CompleteArtwork;
  /** Why it cannot be saved, in words. */
  error: string | null;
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

function problemWith(
  failure: Error | null,
  missing: boolean,
  words: EditWords,
  shared: SharedMessages,
): string | null {
  if (failure instanceof RequestError && failure.status === 404) {
    return words.gone;
  }
  if (failure) {
    return words.notSaved(reasonOf(failure, shared));
  }
  return missing ? words.gone : null;
}

function savedMessage(
  { oneArtistNow }: SavedDetails,
  words: EditWords,
): string {
  return oneArtistNow.length > 0
    ? words.savedAsOneArtist(oneArtistNow)
    : words.saved;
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
  const { served } = useLanguage();
  const words = useMessages(messages);
  const shared = useMessages(sharedMessages);
  const [opened, setOpened] = useState<CompleteArtwork | null>(null);
  const [saved, setSaved] = useState<SavedDetails | null>(null);
  const close = () => onOpenChange(false);
  const { form, session, stops, begin, resume } = useDetailsForm({
    open,
    snapshot,
    savesUnchanged: false,
    save: ({ changes, found, language }) =>
      saveDetails(
        artworkId,
        changes,
        found,
        language,
        AbortSignal.timeout(TIMEOUT_MS),
      ),
    onSaved: (now: SavedDetails, stillOpen) => {
      forgetDraft();
      onSaved(now.artwork);
      if (stillOpen) {
        setSaved(now);
        if (now.artwork.id !== artworkId) {
          onFollow(now.artwork.id);
        }
        close();
      }
    },
  });
  const original = session && opened;
  const changes = form?.review.changed.size ?? 0;
  const guard = useUnsavedGuard(changes > 0, close, {
    // The question is about the form, so that comes back into view.
    onAsk: () => onOpenChange(true),
  });
  const drafts = useDraft(original, session, changes, form, resume);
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
        error: problemWith(form.failure, missing, words, shared),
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
        begin(startOf(complete), served);
        drafts.lookFor(complete, served);
        setSaved(null);
        onOpenChange(true);
      }),
    savedMessage:
      !open && saved?.artwork.id === artworkId
        ? savedMessage(saved, words)
        : null,
    forgetSaved: () => setSaved(null),
  };
}

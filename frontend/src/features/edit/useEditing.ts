import { useEffect, useMemo, useRef, useState } from "react";
import type { Artwork } from "@/lib/api";
import {
  refusedFields,
  type CompleteArtwork,
  type Problems,
} from "@/lib/completeArtwork";
import { RequestError, reasonOf } from "@/lib/api";
import { addStyle, saveDetails } from "./api";
import {
  reviewDraft,
  type Draft,
  type KnownNames,
  type Review,
} from "./editRules";
import {
  changeSession,
  GONE,
  knownNames,
  newSession,
  saveProblem,
  type Session,
} from "./editSession";
import { useDraft, type DraftOffer } from "./useDraft";
import {
  addFoundTag,
  foundReferences,
  takeProposals,
  undoFill,
  undoResult,
  withTyped,
  type FormValues,
  type FoundField,
  type Proposal,
} from "./foundValues";
import type { FoundResult } from "@/lib/lookupApi";
import { useFilterOptions } from "@/hooks/useFilterOptions";
import { nameKey } from "@/lib/searchText";
import { useUnsavedGuard, type UnsavedGuard } from "@/hooks/useUnsavedGuard";

const TIMEOUT_MS = 45_000;

interface LitFields {
  fields: FoundField[];
  /** Another one for every time, so that they light up again. */
  turn: number;
}

export interface EditForm extends Omit<Session, "tried" | "refused" | "before"> {
  known: KnownNames;
  /** Why there is nothing to choose from. */
  namesError: string | null;
  retryNames: () => void;
  review: Review;
  /** The problems to show. */
  problems: Problems;
  /** Take over what the user typed. */
  change: (changes: Partial<Draft>) => void;
  /** Add a style to the list, and choose it. */
  addStyle: (name: string) => void;
  /** Fill in values of a result that was looked up. */
  take: (result: FoundResult, proposals: Proposal[]) => void;
  /** The fields that were filled in just now, until they were lit up. */
  lit: LitFields | null;
  forgetLit: () => void;
  undo: (field: FoundField) => void;
  /** Take everything that came from a result out again. */
  undoAll: (result: FoundResult) => void;
  /** Edits from before, until the user decides about them. */
  offer: DraftOffer | null;
  addTag: (result: FoundResult, tag: string) => void;
  save: () => void;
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
  const [kept, setSession] = useState<Session | null>(null);
  const session = open ? kept : null;
  const [savedId, setSavedId] = useState<string | null>(null);
  const [stops, setStops] = useState(0);
  const [lit, setLit] = useState<LitFields | null>(null);
  // The save that the open form waits for.
  const attemptRef = useRef<object | null>(null);
  // The style that the open form is adding to the list.
  const addingRef = useRef<object | null>(null);
  useEffect(
    () => () => {
      // However the form closed, what comes of a save is not for the next one.
      attemptRef.current = null;
      addingRef.current = null;
    },
    [open],
  );
  const loadedNames = useFilterOptions(open, snapshot);
  // Until the options of the next snapshot have them.
  const [addedStyles, setAddedStyles] = useState<string[]>([]);
  const known = useMemo(() => {
    const names = knownNames(loadedNames);
    const listed = new Set(names.styles.map(nameKey));
    const added = addedStyles.filter((style) => !listed.has(nameKey(style)));
    return { ...names, styles: [...names.styles, ...added] };
  }, [loadedNames.options, addedStyles]);
  const review = useMemo(
    () => session && reviewDraft(session.original, session, known),
    [session?.original, session?.draft, session?.fills, known],
  );
  const close = () => onOpenChange(false);
  const guard = useUnsavedGuard(
    review !== null && review.changed.size > 0,
    close,
    // The question is about the form, so that comes back into view.
    { onAsk: () => onOpenChange(true) },
  );

  const drafts = useDraft(session, review?.changed.size ?? 0, (resumed) =>
    setSession((latest) => latest && { ...latest, ...resumed }),
  );

  const update = (changes: Partial<Session>) =>
    setSession((latest) => latest && { ...latest, ...changes });

  const revise = (change: (values: FormValues) => FormValues) =>
    setSession((latest) => latest && changeSession(latest, change));

  const save = async () => {
    if (!session || !review || session.saving || review.changed.size === 0) {
      return;
    }
    if (Object.keys(review.problems).length > 0) {
      update({ tried: true });
      setStops(stops + 1);
      return;
    }
    const attempt = {};
    attemptRef.current = attempt;
    update({ tried: true, saving: true, error: null, refused: {} });
    try {
      const saved = await saveDetails(
        artworkId,
        review.changes,
        foundReferences(session.fills, review.changes),
        AbortSignal.timeout(TIMEOUT_MS),
      );
      drafts.forget(session.original);
      onSaved(saved);
      if (attemptRef.current === attempt) {
        setSavedId(saved.id);
        if (saved.id !== artworkId) {
          onFollow(saved.id);
        }
        close();
      }
    } catch (error: unknown) {
      if (attemptRef.current === attempt) {
        const refused = refusedFields(error);
        update({ saving: false, refused, error: saveProblem(error, refused) });
        setStops((count) => count + 1);
      }
    }
  };

  const chooseNewStyle = async (name: string) => {
    revise((values) => withTyped(values, { style: name }));
    // What comes of it is only for the form that asked.
    const attempt = {};
    addingRef.current = attempt;
    try {
      await addStyle(name);
    } catch (error: unknown) {
      // Someone else added it meanwhile, which is as good.
      if (!(error instanceof RequestError && error.status === 409)) {
        if (addingRef.current === attempt) {
          update({
            refused: {
              style: `The style could not be added. ${reasonOf(error)}`,
            },
          });
        }
        return;
      }
    }
    // It is in the list either way, until the options of the next snapshot have it.
    setAddedStyles((styles) => [...styles, name]);
  };

  const complete = artwork && "origins" in artwork ? artwork : null;
  return {
    form: session &&
      review && {
        original: session.original,
        draft: session.draft,
        fills: session.fills,
        saving: session.saving,
        error: session.error ?? (missing ? GONE : null),
        known,
        namesError: loadedNames.error,
        retryNames: loadedNames.reload,
        review,
        problems: {
          ...(session.tried ? review.problems : {}),
          ...session.refused,
        },
        change: (changes) => revise((values) => withTyped(values, changes)),
        addStyle: (name) => void chooseNewStyle(name),
        take: (result, proposals) => {
          revise((values) => takeProposals(values, result, proposals));
          setLit((latest) => ({
            fields: proposals.map(({ field }) => field),
            turn: (latest?.turn ?? 0) + 1,
          }));
        },
        lit,
        forgetLit: () => setLit(null),
        elsewhere: session.elsewhere,
        offer: drafts.offer,
        undo: (field) => revise((values) => undoFill(values, field)),
        undoAll: ({ reference }) =>
          revise((values) => undoResult(values, reference)),
        addTag: (result, tag) =>
          revise((values) => addFoundTag(values, result, tag, known)),
        save: () => void save(),
        guard: {
          ...guard,
          // What is being saved can no longer be taken back.
          requestLeave: () => session.saving || guard.requestLeave(),
          requestInstead: (action) =>
            session.saving || guard.requestInstead(action),
          discard: () => {
            drafts.forget(session.original);
            guard.discard();
          },
        },
      },
    stops,
    start:
      complete &&
      (() => {
        setSession(newSession(complete));
        drafts.lookFor(complete);
        setSavedId(null);
        onOpenChange(true);
      }),
    savedMessage: !open && savedId === artworkId ? "Details saved." : null,
    forgetSaved: () => setSavedId(null),
  };
}

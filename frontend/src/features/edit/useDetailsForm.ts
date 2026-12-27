import { useEffect, useMemo, useRef, useState } from "react";
import { useFilterOptions } from "@/hooks/useFilterOptions";
import { reasonOf, RequestError } from "@/lib/requestErrors";
import {
  refusedFields,
  type CompleteArtwork,
  type Problems,
} from "@/lib/completeArtwork";
import type { FoundResult } from "@/lib/lookupApi";
import { nameKey } from "@/lib/searchText";
import { addStyle } from "./api";
import { reviewDraft, type KnownNames, type Review } from "./editRules";
import {
  changeSession,
  knownNames,
  newSession,
  withStart,
  type Resumed,
  type Session,
} from "./editSession";
import type { Draft, FormStart } from "./formStart";
import {
  addFoundName,
  foundReferences,
  takeProposals,
  undoFill,
  undoResult,
  withTyped,
  type FormValues,
  type FoundField,
  type FoundReferences,
  type Proposal,
} from "./foundValues";
import { fieldsOfWork, takeWork } from "./valuesOfWork";

interface LitFields {
  fields: FoundField[];
  /** Another one for every time, so that they light up again. */
  turn: number;
}

/** What is in the form, and what can be done with it. */
export interface DetailsForm
  extends Omit<Session, "tried" | "refused" | "before"> {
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
  undoAll: (result: Pick<FoundResult, "reference">) => void;
  addTag: (result: FoundResult, tag: string) => void;
  /** Fill in all that another work has. */
  takeWork: (work: CompleteArtwork) => void;
  save: () => void;
}

/** What the user leaves in the form, for whoever saves it. */
export interface DetailsToSave extends Pick<Review, "changes" | "values"> {
  /** Where the changes that were looked up came from. */
  found: FoundReferences;
}

interface DetailsFormOptions<Saved> {
  open: boolean;
  snapshot: number | null;
  /** Whether there is something to save when nothing was changed. */
  savesUnchanged: boolean;
  save: (
    details: DetailsToSave,
    /** The same for a start that only became known since. */
    from: (start: FormStart) => DetailsToSave,
  ) => Promise<Saved>;
  /** Saved, also when the user has left the form meanwhile. Then it is not open. */
  onSaved: (saved: Saved, stillOpen: boolean) => void;
  /** Say why it was not saved, unless the fields tell it. Null when something else on
   * the page does. */
  problemOf: (error: unknown) => string | null;
}

export interface DetailsFormState {
  /** Null while the form is closed. */
  form: DetailsForm | null;
  session: Session | null;
  /** Counts how often saving was held up by a field that is not right. */
  stops: number;
  begin: (start: FormStart) => void;
  /** Go on from another start, and keep what the user filled in. */
  follow: (start: FormStart) => void;
  /** Go back to the form, and hear nothing more of the save that it waits for. */
  stopSaving: () => void;
  /** Go on with what was in the form before. */
  resume: (resumed: Resumed) => void;
}

/**
 * Fill in details, by typing or from a lookup. The form knows what it started from, and
 * not whether that is an artwork: whoever shows it says what saving does.
 */
export function useDetailsForm<Saved>({
  open,
  snapshot,
  savesUnchanged,
  save: saveIt,
  onSaved,
  problemOf,
}: DetailsFormOptions<Saved>): DetailsFormState {
  const [kept, setSession] = useState<Session | null>(null);
  const session = open ? kept : null;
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
    () => session && reviewDraft(session.start, session, known),
    [session?.start, session?.draft, session?.fills, known],
  );

  const light = (fields: FoundField[]) =>
    setLit((latest) => ({ fields, turn: (latest?.turn ?? 0) + 1 }));

  const update = (changes: Partial<Session>) =>
    setSession((latest) => latest && { ...latest, ...changes });

  const revise = (change: (values: FormValues) => FormValues) =>
    setSession((latest) => latest && changeSession(latest, change));

  const detailsOf = (from: Session): DetailsToSave => {
    const { changes, values } = reviewDraft(from.start, from, known);
    return { changes, values, found: foundReferences(from.fills, changes) };
  };

  const save = async () => {
    if (!session || !review || session.saving) {
      return;
    }
    const { changed, problems } = review;
    if (changed.size === 0 && !savesUnchanged) {
      return;
    }
    if (Object.keys(problems).length > 0) {
      update({ tried: true });
      setStops(stops + 1);
      return;
    }
    const attempt = {};
    attemptRef.current = attempt;
    update({ tried: true, saving: true, error: null, refused: {} });
    try {
      const saved = await saveIt(detailsOf(session), (start) =>
        detailsOf(withStart(session, start)),
      );
      onSaved(saved, attemptRef.current === attempt);
    } catch (error: unknown) {
      if (attemptRef.current === attempt) {
        const refused = refusedFields(error);
        const told = Object.keys(refused).length > 0;
        update({
          saving: false,
          refused,
          error: told ? null : problemOf(error),
        });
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

  return {
    form: session &&
      review && {
        start: session.start,
        draft: session.draft,
        fills: session.fills,
        elsewhere: session.elsewhere,
        saving: session.saving,
        error: session.error,
        known,
        namesError:
          loadedNames.error &&
          `The filters could not be loaded. ${reasonOf(loadedNames.error)}`,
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
          light(proposals.map(({ field }) => field));
        },
        lit,
        forgetLit: () => setLit(null),
        undo: (field) => revise((values) => undoFill(values, field)),
        undoAll: ({ reference }) =>
          revise((values) => undoResult(values, reference)),
        addTag: (result, tag) =>
          revise((values) => addFoundName(values, "tags", result, tag, known)),
        takeWork: (work) => {
          const { start } = session;
          light(fieldsOfWork(work, session, known));
          revise((values) => takeWork({ ...values, start }, work, known));
        },
        save: () => void save(),
      },
    session,
    stops,
    begin: (start) => setSession(newSession(start)),
    follow: (start) =>
      setSession((latest) => latest && withStart(latest, start)),
    stopSaving: () => {
      attemptRef.current = null;
      update({ saving: false });
    },
    resume: update,
  };
}

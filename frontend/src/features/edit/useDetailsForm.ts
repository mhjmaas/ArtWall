import { useEffect, useMemo, useRef, useState } from "react";
import { useMessages } from "@/hooks/useMessages";
import type { Language } from "@/lib/language/language";
import { sharedMessages } from "@/lib/language/messages";
import { asError, inWords, whyRefused } from "@/lib/requestErrors";
import {
  refusedDetails,
  type CompleteArtwork,
  type DetailField,
} from "@/lib/completeArtwork";
import type { FoundResult } from "@/lib/lookupApi";
import { reviewDraft, type KnownNames, type Review } from "./editRules";
import {
  answerToSave,
  changeSession,
  newSession,
  withSameArtist,
  withStart,
  type Resumed,
  type ResumedForm,
  type Session,
} from "./editSession";
import type { Draft, FormStart } from "./formStart";
import type { SameArtist } from "./sameArtist";
import {
  addFoundName,
  foundReferences,
  fromResult,
  takeProposals,
  undoFill,
  undoResult,
  withTyped,
  type FormValues,
  type FoundField,
  type FoundReferences,
  type Proposal,
} from "@/features/edit/found/foundValues";
import { messages } from "./messages";
import { useNames } from "./useNames";
import { fieldsOfWork, takeWork } from "@/features/edit/found/valuesOfWork";

interface LitFields {
  fields: FoundField[];
  /** Another one for every time, so that they light up again. */
  turn: number;
}

/** What is in the form, and what can be done with it. */
export interface DetailsForm
  extends Omit<Session, "tried" | "refused" | "styleError" | "before"> {
  /** That of the wall. */
  snapshot: number | null;
  known: KnownNames;
  namesLoaded: boolean;
  /** There is nothing to choose from, because it could not be loaded. */
  namesFailed: boolean;
  retryNames: () => void;
  review: Review;
  /** The problems to show, in words. */
  problems: Partial<Record<DetailField, string>>;
  /** Take over what the user typed. */
  change: (changes: Partial<Draft>) => void;
  /** Say that another name is of the same artist, or take that back. */
  answerSameArtist: (answer: SameArtist | null) => void;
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
  /** That of what was typed. */
  language: Language;
  /** Where the changes that were looked up came from. */
  found: FoundReferences;
  /** What the user said yes to about the artist that they typed. */
  sameArtist: SameArtist | null;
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
  /** Not saved, for a reason that no field tells. Without this, it is the failure of
   * the form. */
  onFailed?: (error: unknown) => void;
}

export interface DetailsFormState {
  /** Null while the form is closed. */
  form: DetailsForm | null;
  session: Session | null;
  /** Counts how often saving was held up by a field that is not right. */
  stops: number;
  /** Open it in a language, which it keeps. */
  begin: (start: FormStart, language: Language) => void;
  /** Go on from another start, and keep what the user filled in. */
  follow: (start: FormStart) => void;
  /** Go back to the form, and hear nothing more of the save that it waits for. */
  stopSaving: () => void;
  /** Go on with what was in the form before. */
  resume: (resumed: Resumed | ResumedForm) => void;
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
  onFailed,
}: DetailsFormOptions<Saved>): DetailsFormState {
  const words = useMessages(messages);
  const shared = useMessages(sharedMessages);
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
  const names = useNames(open, snapshot);
  const { known } = names;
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
    return {
      changes,
      values,
      language: from.language,
      found: foundReferences(from.fills, changes),
      sameArtist: answerToSave(from, changes),
    };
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
    update({
      tried: true,
      saving: true,
      failure: null,
      refused: {},
      styleError: null,
    });
    try {
      const saved = await saveIt(detailsOf(session), (start) =>
        detailsOf(withStart(session, start)),
      );
      onSaved(saved, attemptRef.current === attempt);
    } catch (error: unknown) {
      if (attemptRef.current === attempt) {
        const refused = refusedDetails(error);
        const told = Object.keys(refused).length > 0;
        update({
          saving: false,
          refused,
          failure: told || onFailed ? null : asError(error),
        });
        if (!told) {
          onFailed?.(error);
        }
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
      await names.addStyle(name);
    } catch (error: unknown) {
      if (addingRef.current === attempt) {
        update({ styleError: asError(error) });
      }
    }
  };

  return {
    form: session &&
      review && {
        language: session.language,
        start: session.start,
        draft: session.draft,
        fills: session.fills,
        elsewhere: session.elsewhere,
        sameArtist: session.sameArtist,
        saving: session.saving,
        failure: session.failure,
        snapshot,
        known,
        namesLoaded: names.loaded,
        namesFailed: names.failed,
        retryNames: names.retry,
        review,
        problems: {
          ...inWords(
            {
              ...(session.tried ? review.problems : {}),
              ...session.refused,
            },
            shared,
          ),
          ...(session.styleError && {
            style: words.styleNotAdded(whyRefused(session.styleError, shared)),
          }),
        },
        change: (changes) => revise((values) => withTyped(values, changes)),
        answerSameArtist: (answer) => setSession((latest) => latest && withSameArtist(latest, answer)),
        addStyle: (name) => void chooseNewStyle(name),
        take: (result, proposals) => {
          revise((values) => takeProposals(values, fromResult(result), proposals));
          light(proposals.map(({ field }) => field));
        },
        lit,
        forgetLit: () => setLit(null),
        undo: (field) => revise((values) => undoFill(values, field)),
        undoAll: ({ reference }) =>
          revise((values) => undoResult(values, reference)),
        addTag: (result, tag) =>
          revise((values) => addFoundName(values, "tags", fromResult(result), tag, known)),
        takeWork: (work) => {
          const { start } = session;
          light(fieldsOfWork(work, session, known));
          revise((values) => takeWork({ ...values, start }, work, known));
        },
        save: () => void save(),
      },
    session,
    stops,
    begin: (start, language) => setSession(newSession(start, language)),
    follow: (start) =>
      setSession((latest) => latest && withStart(latest, start)),
    stopSaving: () => {
      attemptRef.current = null;
      update({ saving: false });
    },
    resume: update,
  };
}

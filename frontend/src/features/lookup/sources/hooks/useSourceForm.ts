import { useMemo, useRef, useState } from "react";
import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";
import { asError, inWords, reasonOf, refusedFields } from "@/lib/requestErrors";
import type { Told } from "@/lib/told";
import { changeCount, draftOf, saveSource, type Source, type SourceDraft } from "@/features/lookup/sources/api";
import { messages } from "@/features/lookup/sources/messages";
import type { SourceListState } from "./useSourceList";

/** What is wrong with each field, as the server told it. */
export type SourceProblems = Partial<Record<string, Told>>;

/** How Artwall reads a source, which is saved by hand. */
export interface SourceForm {
  /** As it is stored. Null for a new one. */
  source: Source | null;
  draft: SourceDraft;
  changes: number;
  /** What is wrong with each field, in words. */
  problems: Partial<Record<string, string>>;
  /** Why it could not be saved, when that is about no field, in words. */
  error: string | null;
  saving: boolean;
  /** Its fields show. Those of a new source always do. */
  open: boolean;
  setOpen: (open: boolean) => void;
  change: (changes: Partial<SourceDraft>) => void;
  save: () => void;
  /** Drop the changes. */
  reset: () => void;
  /** Show what the server did not accept, and go to the first of it. */
  refuse: (problems: SourceProblems) => void;
  /** Counts how often something was not accepted. */
  stops: number;
}

/** What is typed for one source, which goes when another one opens. */
interface Session {
  /** The level of the sources that it is about. */
  level: string | null;
  edits: Partial<SourceDraft>;
  problems: SourceProblems;
  /** Why it could not be saved, when that is about no field. */
  failure: Error | null;
  open: boolean;
}

const fresh = (level: string | null): Session => ({
  level,
  edits: {},
  problems: {},
  failure: null,
  open: false,
});

/**
 * Change how Artwall reads one source. Only the edits are kept, and not what is stored
 * beside them, so that the limits of the source can be saved meanwhile.
 */
export function useSourceForm(
  level: string | null,
  { list, change, update }: SourceListState,
  /** It was stored, and is a new one when it was not there before. */
  onSaved: (saved: "added" | "changed") => void,
): SourceForm {
  const words = useMessages(messages);
  const shared = useMessages(sharedMessages);
  const [session, setSession] = useState(() => fresh(level));
  const [saving, setSaving] = useState(false);
  const [stops, setStops] = useState(0);
  if (session.level !== level) {
    setSession(fresh(level));
  }
  const levelRef = useRef(level);
  levelRef.current = level;

  const source = list?.find(({ id }) => id === level) ?? null;
  const { edits } = session;
  // A test tells what it found for as long as this stays the same.
  const draft = useMemo(
    () => ({ ...draftOf(source), ...edits }),
    [source, edits],
  );
  const changes = changeCount(source, draft);

  const revise = (changed: Partial<Session>) =>
    setSession((latest) =>
      latest.level === level ? { ...latest, ...changed } : latest,
    );
  const refuse = (problems: SourceProblems) => {
    revise({ problems, open: true });
    setStops((count) => count + 1);
  };

  const store = async () => {
    if (source) {
      await update(source.id, (stored) =>
        saveSource(stored, { ...draftOf(stored), ...edits }),
      );
    } else {
      const added = await saveSource(null, draft);
      change((latest) => [...latest, added]);
    }
  };
  const save = async () => {
    if (saving) {
      return;
    }
    setSaving(true);
    revise({ failure: null });
    try {
      await store();
      revise({ edits: {}, problems: {} });
      if (levelRef.current === level) {
        onSaved(source ? "changed" : "added");
      }
    } catch (reason: unknown) {
      const refused = refusedFields(reason);
      if (Object.keys(refused).length > 0) {
        refuse(refused);
      } else {
        revise({ failure: asError(reason) });
      }
    } finally {
      setSaving(false);
    }
  };

  return {
    source,
    draft,
    changes,
    problems: inWords(session.problems, shared),
    error:
      session.failure &&
      words.own.notSaved(reasonOf(session.failure, shared)),
    saving,
    open: session.open,
    setOpen: (open) => revise({ open }),
    change: (changed) => {
      // What is being saved does not change any more.
      if (!saving) {
        revise({
          edits: { ...edits, ...changed },
          problems: Object.fromEntries(
            Object.entries(session.problems).filter(
              ([field]) => !(field in changed),
            ),
          ),
          failure: null,
        });
      }
    },
    save: () => void save(),
    reset: () => revise({ edits: {}, problems: {}, failure: null }),
    refuse,
    stops,
  };
}

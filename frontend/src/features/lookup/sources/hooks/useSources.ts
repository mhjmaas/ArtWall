import { useState } from "react";
import { fieldProblems, reasonOf, RequestError } from "@/lib/api";
import {
  changeCount,
  draftOf,
  removeSource,
  saveSource,
  type Source,
  type SourceDraft,
} from "@/features/lookup/sources/api";
import { useSourceList } from "./useSourceList";
import { useUnsavedGuard, type UnsavedGuard } from "@/hooks/useUnsavedGuard";

export type SourceProblems = Partial<Record<string, string>>;

/** The source in the form. */
export interface SourceForm {
  /** As it is stored. Null for a new one. */
  source: Source | null;
  draft: SourceDraft;
  changes: number;
  problems: SourceProblems;
  /** It is being saved or removed, so it cannot change. */
  saving: boolean;
  /** Counts how often the form was opened by the user, to bring it into view. */
  opened: number;
  change: (changes: Partial<SourceDraft>) => void;
  save: () => void;
  remove: () => void;
  /** Show what the server did not accept, and go to the first of it. */
  refuse: (problems: SourceProblems) => void;
  /** Counts how often something was not accepted. */
  stops: number;
}

/** What else on the page can have unsaved changes, and is dropped with them. */
export interface Beside {
  changes: number;
  saving: boolean;
  reset: () => void;
}

export interface Sources {
  /** In search order. Null until they are loaded. */
  list: Source[] | null;
  loadError: string | null;
  reload: () => void;
  form: SourceForm;
  guard: UnsavedGuard;
  /** Open a source, or null for a new one. */
  open: (source: Source | null, onOpened?: () => void) => void;
  /** Do something else that drops the changes, after asking when there are any. */
  instead: (action: () => void) => void;
  setEnabled: (source: Source, enabled: boolean) => void;
  /** A source changed besides what is in the form. */
  replace: (source: Source) => void;
  /** What went wrong last, and what went well. */
  error: string | null;
  note: string | null;
}

/** Load the metadata sources, and change them one at a time in a form. */
export function useSources(onLeave: () => void, beside: Beside): Sources {
  const [openId, setOpenId] = useState<string | null>(null);
  const [draft, setDraft] = useState(() => draftOf(null));
  const [problems, setProblems] = useState<SourceProblems>({});
  const [saving, setSaving] = useState(false);
  const [opened, setOpened] = useState(0);
  const [stops, setStops] = useState(0);
  const [note, setNote] = useState<string | null>(null);

  const sources = useSourceList((loaded) => show(loaded[0] ?? null));
  const { list, change, replace, setError } = sources;

  const source = list?.find(({ id }) => id === openId) ?? null;
  const changes = changeCount(source, draft);
  const guard = useUnsavedGuard(changes + beside.changes > 0, onLeave);

  const busy = saving || beside.saving;
  const instead = (action: () => void) => {
    if (!busy) {
      guard.requestInstead(() => {
        beside.reset();
        action();
      });
    }
  };

  const show = (shown: Source | null) => {
    setOpenId(shown?.id ?? null);
    setDraft(draftOf(shown));
    setProblems({});
    setError(null);
    setNote(null);
  };

  const refuse = (refused: SourceProblems) => {
    setProblems(refused);
    setStops((count) => count + 1);
  };

  const save = async () => {
    if (saving || changes === 0) {
      return;
    }
    setSaving(true);
    setError(null);
    setNote(null);
    try {
      const saved = await saveSource(source, draft);
      if (openId === null) {
        change((latest) => [...latest, saved]);
      } else {
        replace(saved);
      }
      show(saved);
      setNote("Source saved.");
    } catch (reason: unknown) {
      const refused = fieldProblems(reason);
      refuse(refused);
      if (Object.keys(refused).length === 0) {
        setError(`The source could not be saved. ${reasonOf(reason)}`);
      }
    } finally {
      setSaving(false);
    }
  };

  const remove = async () => {
    if (!source || saving) {
      return;
    }
    // So that nothing is typed or opened that would be lost with it.
    setSaving(true);
    try {
      await removeSource(source.id);
    } catch (reason: unknown) {
      // Somebody else was faster.
      if (!(reason instanceof RequestError && reason.status === 404)) {
        setError(`${source.name} could not be removed. ${reasonOf(reason)}`);
        return;
      }
    } finally {
      setSaving(false);
    }
    const others = (all: Source[]) =>
      all.filter(({ id }) => id !== source.id);
    change(others);
    show(others(list ?? [])[0] ?? null);
    setNote(`${source.name} removed.`);
  };

  return {
    list,
    loadError: sources.loadError,
    reload: sources.reload,
    form: {
      source,
      draft,
      changes,
      problems,
      saving,
      opened,
      stops,
      change: (changed) => {
        // What is being saved does not change any more.
        if (!saving) {
          setDraft((latest) => ({ ...latest, ...changed }));
          setProblems((latest) =>
            Object.fromEntries(
              Object.entries(latest).filter(([field]) => !(field in changed)),
            ),
          );
          setError(null);
          setNote(null);
        }
      },
      save: () => void save(),
      remove: () => void remove(),
      refuse,
    },
    guard: {
      ...guard,
      requestLeave: () => {
        if (!busy) {
          guard.requestLeave();
        }
      },
    },
    open: (chosen, onOpened) =>
      instead(() => {
        show(chosen);
        onOpened?.();
        setOpened((count) => count + 1);
      }),
    instead: (action) =>
      instead(() => {
        show(source);
        action();
      }),
    setEnabled: sources.setEnabled,
    replace,
    error: sources.error,
    note,
  };
}

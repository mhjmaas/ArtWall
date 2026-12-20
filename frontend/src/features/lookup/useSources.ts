import { useEffect, useRef, useState } from "react";
import { errorMessage, fieldProblems, RequestError } from "@/lib/api";
import {
  changeCount,
  draftOf,
  removeSource,
  requestSources,
  saveSource,
  switchSource,
  type Source,
  type SourceDraft,
} from "./sourceApi";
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

export interface Sources {
  /** In search order. Null until they are loaded. */
  list: Source[] | null;
  loadError: string | null;
  reload: () => void;
  form: SourceForm;
  guard: UnsavedGuard;
  /** Open a source, or null for a new one. */
  open: (source: Source | null) => void;
  setEnabled: (source: Source, enabled: boolean) => void;
  /** What went wrong last, and what went well. */
  error: string | null;
  note: string | null;
}

/** Why something did not work, in the words of the server if it told. */
export function reasonOf(error: unknown): string {
  return (error instanceof RequestError && error.reason) || errorMessage(error);
}

/** Load the metadata sources, and change them one at a time in a form. */
export function useSources(onLeave: () => void): Sources {
  const [list, setList] = useState<Source[] | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);
  const [openId, setOpenId] = useState<string | null>(null);
  const [draft, setDraft] = useState(() => draftOf(null));
  const [problems, setProblems] = useState<SourceProblems>({});
  const [saving, setSaving] = useState(false);
  const [opened, setOpened] = useState(0);
  const [stops, setStops] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [note, setNote] = useState<string | null>(null);
  const switchingRef = useRef(new Set<string>());

  const source = list?.find(({ id }) => id === openId) ?? null;
  const changes = changeCount(source, draft);
  const guard = useUnsavedGuard(changes > 0, onLeave);

  const show = (shown: Source | null) => {
    setOpenId(shown?.id ?? null);
    setDraft(draftOf(shown));
    setProblems({});
    setError(null);
    setNote(null);
  };

  useEffect(() => {
    const controller = new AbortController();
    setLoadError(null);
    requestSources(controller.signal).then(
      (loaded) => {
        setList(loaded);
        show(loaded[0] ?? null);
      },
      (reason: unknown) => {
        if (!controller.signal.aborted) {
          setLoadError(reasonOf(reason));
        }
      },
    );
    return () => controller.abort();
  }, [attempt]);

  const replace = (saved: Source) =>
    setList(
      (latest) =>
        latest?.map((one) => (one.id === saved.id ? saved : one)) ?? null,
    );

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
      const saved = await saveSource(openId, draft);
      if (openId === null) {
        setList((latest) => [...(latest ?? []), saved]);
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
    const others = (sources: Source[] | null) =>
      sources?.filter(({ id }) => id !== source.id) ?? [];
    setList(others);
    show(others(list)[0] ?? null);
    setNote(`${source.name} removed.`);
  };

  const setEnabled = async (switched: Source, enabled: boolean) => {
    const switching = switchingRef.current;
    if (switching.has(switched.id)) {
      return;
    }
    switching.add(switched.id);
    setError(null);
    try {
      replace(await switchSource(switched.id, enabled));
    } catch (reason: unknown) {
      setError(`${switched.name} could not be switched. ${reasonOf(reason)}`);
    } finally {
      switching.delete(switched.id);
    }
  };

  return {
    list,
    loadError,
    reload: () => setAttempt((count) => count + 1),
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
        if (!saving) {
          guard.requestLeave();
        }
      },
    },
    open: (chosen) => {
      if (!saving) {
        guard.requestInstead(() => {
          show(chosen);
          setOpened((count) => count + 1);
        });
      }
    },
    setEnabled: (switched, enabled) => void setEnabled(switched, enabled),
    error,
    note,
  };
}

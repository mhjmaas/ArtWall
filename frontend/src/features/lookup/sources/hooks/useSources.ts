import { useRef, useState } from "react";
import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";
import { asError, reasonOf, RequestError } from "@/lib/requestErrors";
import type { SavedFields } from "@/features/lookup/useSavedFields";
import { useWebSearch, type WebSearchState } from "@/features/lookup/web/useWebSearch";
import { removeSource, type Source } from "@/features/lookup/sources/api";
import { messages } from "@/features/lookup/sources/messages";
import { useContact, type Contact } from "./useContact";
import { useLevelFields } from "./useLevelFields";
import { useSourceForm, type SourceForm } from "./useSourceForm";
import { useSourceList, type SourceListState } from "./useSourceList";

/** What came of the last change. */
type Done =
  | "added"
  | "saved"
  | "contact-saved"
  | "contact-removed"
  | { removed: string };

export interface SourcesState extends SourceListState {
  /** How Artwall reads the source that is open. */
  form: SourceForm;
  web: WebSearchState;
  contact: Contact;
  /** What is saved by leaving it on the level that is open. */
  fields: SavedFields;
  /** What came of the last change, in words, when that does not show by itself. */
  told: string | null;
  remove: (source: Source) => void;
  removing: boolean;
  /** Why the source could not be removed, in words. */
  removeError: string | null;
}

/** Everything about where details come from, for the overview and for the one source
 * that is open. */
export function useSources(
  /** The user is at the sources. */
  open: boolean,
  /** What is open a level deeper than the overview, or null. */
  level: string | null,
  onUp: () => void,
): SourcesState {
  const sources = useSourceList();
  const words = useMessages(messages);
  const shared = useMessages(sharedMessages);
  const [done, setDone] = useState<Done | null>(null);
  const [removing, setRemoving] = useState(false);
  const [notRemoved, setNotRemoved] = useState<{
    name: string;
    reason: Error;
  } | null>(null);
  const [seen, setSeen] = useState({ open, level });
  if (seen.open !== open || seen.level !== level) {
    setSeen({ open, level });
    setNotRemoved(null);
    // What came of adding or removing a source is told on the way up from it.
    const wentUp = open && seen.open && level === null;
    if (!wentUp) {
      setDone(null);
    }
  }

  const web = useWebSearch();
  const contact = useContact((address) =>
    setDone(address ? "contact-saved" : "contact-removed"),
  );
  const fields = useLevelFields(level, sources, web, contact);

  const levelRef = useRef(level);
  levelRef.current = level;

  const form = useSourceForm(level, sources, (saved) => {
    setDone(saved === "added" ? "added" : "saved");
    if (saved === "added") {
      onUp();
    }
  });

  const remove = async ({ id, name }: Source) => {
    setRemoving(true);
    setNotRemoved(null);
    try {
      await removeSource(id);
    } catch (reason: unknown) {
      // Somebody else was faster.
      if (!(reason instanceof RequestError && reason.status === 404)) {
        setNotRemoved({ name, reason: asError(reason) });
        return;
      }
    } finally {
      setRemoving(false);
    }
    if (levelRef.current === id) {
      // Nothing is left of it to ask about on the way up.
      form.reset();
      fields.reset();
      onUp();
    }
    sources.change((all) => all.filter((one) => one.id !== id));
    setDone({ removed: name });
  };

  const doneWords = (what: Done): string => {
    switch (what) {
      case "added":
        return words.own.added;
      case "saved":
        return words.own.saved;
      case "contact-saved":
        return words.contact.saved;
      case "contact-removed":
        return words.contact.removed;
      default:
        return words.own.removed(what.removed);
    }
  };

  return {
    ...sources,
    form: {
      ...form,
      change: (changed) => {
        setDone(null);
        form.change(changed);
      },
    },
    web,
    contact,
    fields: {
      ...fields,
      change: (name, value) => {
        setDone(null);
        fields.change(name, value);
      },
      put: (values) => {
        setDone(null);
        fields.put(values);
      },
    },
    told: done && doneWords(done),
    remove: (source) => void remove(source),
    removing,
    removeError:
      notRemoved &&
      words.own.notRemoved(
        notRemoved.name,
        reasonOf(notRemoved.reason, shared),
      ),
  };
}

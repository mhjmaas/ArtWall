import { useRef, useState } from "react";
import { reasonOf, RequestError } from "@/lib/requestErrors";
import type { SavedFields } from "@/features/lookup/useSavedFields";
import { useWebSearch, type WebSearchState } from "@/features/lookup/web/useWebSearch";
import { removeSource, type Source } from "@/features/lookup/sources/api";
import { useContact, type Contact } from "./useContact";
import { useLevelFields } from "./useLevelFields";
import { useSourceForm, type SourceForm } from "./useSourceForm";
import { useSourceList, type SourceListState } from "./useSourceList";

export interface SourcesState extends SourceListState {
  /** How Artwall reads the source that is open. */
  form: SourceForm;
  web: WebSearchState;
  contact: Contact;
  /** What is saved by leaving it on the level that is open. */
  fields: SavedFields;
  /** What came of the last change, when that does not show by itself. */
  told: string | null;
  remove: (source: Source) => void;
  removing: boolean;
  /** Why the source could not be removed. */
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
  const [told, setTold] = useState<string | null>(null);
  const [removing, setRemoving] = useState(false);
  const [removeError, setRemoveError] = useState<string | null>(null);
  const [seen, setSeen] = useState({ open, level });
  if (seen.open !== open || seen.level !== level) {
    setSeen({ open, level });
    setRemoveError(null);
    // What came of adding or removing a source is told on the way up from it.
    const wentUp = open && seen.open && level === null;
    if (!wentUp) {
      setTold(null);
    }
  }

  const web = useWebSearch();
  const contact = useContact((address) =>
    setTold(address ? "Contact address saved." : "Contact address removed."),
  );
  const fields = useLevelFields(level, sources, web, contact);

  const levelRef = useRef(level);
  levelRef.current = level;

  const form = useSourceForm(level, sources, (saved) => {
    setTold(saved === "added" ? "Source added." : "Source saved.");
    if (saved === "added") {
      onUp();
    }
  });

  const remove = async ({ id, name }: Source) => {
    setRemoving(true);
    setRemoveError(null);
    try {
      await removeSource(id);
    } catch (reason: unknown) {
      // Somebody else was faster.
      if (!(reason instanceof RequestError && reason.status === 404)) {
        setRemoveError(`${name} could not be removed. ${reasonOf(reason)}`);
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
    setTold(`${name} removed.`);
  };

  return {
    ...sources,
    form: {
      ...form,
      change: (changed) => {
        setTold(null);
        form.change(changed);
      },
    },
    web,
    contact,
    fields: {
      ...fields,
      change: (name, value) => {
        setTold(null);
        fields.change(name, value);
      },
      put: (values) => {
        setTold(null);
        fields.put(values);
      },
    },
    told,
    remove: (source) => void remove(source),
    removing,
    removeError,
  };
}

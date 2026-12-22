import { useEffect, useRef, useState } from "react";
import type { CuratorModel, ModelSettings } from "./api";
import { listsNone, type ModelLink } from "./modelLink";
import type { CuratorModelState } from "./useCuratorModel";

/** After this long without typing, in milliseconds, what is typed is tried. */
const PAUSE_MS = 1_200;
/** An address that names a computer, so that it is worth trying. */
const NAMES_COMPUTER = /^\s*https?:\/\/[^/\s]/i;

export type TextField = "address" | "model" | "key";

export interface Draft {
  address: string;
  model: string;
  /** A new key, which is not shown again once its field is left. */
  key: string;
}

export interface ModelDraft {
  draft: Draft;
  /** The connection to the address and key as they are typed. */
  link: ModelLink;
  /** Whether the name of the model is typed, as the address lists none. */
  typing: boolean;
  /** What is typed, to save with another change. */
  typed: () => Partial<ModelSettings>;
  change: (name: TextField, value: string) => void;
  /** A field was left, so what is in it is complete. */
  leave: (name: TextField) => void;
  choose: (model: string) => void;
}

/** What is typed for the Curator's model. It is saved, which connects to the address,
 * once a field is left, and the address and key also after a pause in typing. */
export function useModelDraft(
  { link: storedLink, problems, save }: CuratorModelState,
  model: CuratorModel,
): ModelDraft {
  const [draft, setDraft] = useState<Draft>(() => ({
    address: model.address,
    model: model.model,
    key: "",
  }));
  // A key that a pause stored, which stays in its field while it is typed in.
  const [storedKey, setStoredKey] = useState<string | null>(null);
  const timerRef = useRef<number | undefined>(undefined);
  useEffect(() => () => window.clearTimeout(timerRef.current), []);

  const newKey = (key: string) => key.trim() !== "" && key !== storedKey;
  // What the stored address has says nothing about another one that is typed.
  const changing = draft.address.trim() !== model.address || newKey(draft.key);
  const link: ModelLink = changing ? { state: "none" } : storedLink;
  const typing = listsNone(link);

  const typed = (): Partial<ModelSettings> => ({
    address: draft.address,
    ...(typing ? { model: draft.model } : {}),
    ...(newKey(draft.key) ? { key: draft.key } : {}),
  });

  const emptyKey = (key: string) => {
    setDraft((latest) => (latest.key === key ? { ...latest, key: "" } : latest));
    // The same key can be entered again, such as after it was removed.
    setStoredKey(null);
  };

  /** Try the address and key after a pause, when they may be complete. */
  const tryAfterPause = (name: TextField, latest: Draft) => {
    const { address, key } = latest;
    if (name === "model" || !NAMES_COMPUTER.test(address)) {
      return;
    }
    if (name === "key") {
      if (newKey(key)) {
        timerRef.current = window.setTimeout(() => {
          void save({ address, key }).then((saved) => {
            if (saved) {
              setStoredKey(key);
            }
          });
        }, PAUSE_MS);
      }
      return;
    }
    // A key must never go to the server of an address that is only half typed.
    if (!model.has_key && !key.trim()) {
      timerRef.current = window.setTimeout(() => void save({ address }), PAUSE_MS);
    }
  };

  return {
    draft,
    link,
    typing,
    typed,
    change: (name, value) => {
      window.clearTimeout(timerRef.current);
      const latest = { ...draft, [name]: value };
      setDraft(latest);
      tryAfterPause(name, latest);
    },
    leave: (name) => {
      window.clearTimeout(timerRef.current);
      const changed =
        name === "key"
          ? newKey(draft.key)
          : draft[name].trim() !== model[name];
      if (name === "key" && !changed) {
        emptyKey(draft.key);
      }
      // Also when it is as stored again, which settles what was wrong with it.
      if (changed || Object.keys(problems).length > 0) {
        const sent = typed();
        void save(sent).then((saved) => {
          // Once it is stored, a key is not shown again. It may have waited for
          // the address to be right.
          if (saved && sent.key) {
            emptyKey(sent.key);
          }
        });
      }
    },
    choose: (name) => {
      setDraft((latest) => ({ ...latest, model: name }));
      void save({ model: name });
    },
  };
}

import { useEffect, useRef, useState } from "react";
import { fieldProblems, reasonOf } from "@/lib/api";
import { requestContact, saveContact } from "@/features/lookup/sources/api";

export interface Contact {
  address: string;
  setAddress: (address: string) => void;
  problem: string | undefined;
  /** What came of the last save. */
  note: string | null;
  /** Store what was typed, unless that is what is stored. */
  save: () => void;
}

/** The contact address that some sources receive, saved as soon as it is done. */
export function useContact(): Contact {
  const [address, setAddress] = useState("");
  const [problem, setProblem] = useState<string>();
  const [note, setNote] = useState<string | null>(null);
  const storedRef = useRef("");
  // What is typed now, for a save that waited for the one before.
  const typedRef = useRef("");
  const touchedRef = useRef(false);
  // One save at a time and after loading, so that the last one typed is the one
  // stored.
  const savingRef = useRef(Promise.resolve());

  useEffect(() => {
    const controller = new AbortController();
    savingRef.current = requestContact(controller.signal).then(
      (stored) => {
        storedRef.current = stored ?? "";
        if (!touchedRef.current) {
          typedRef.current = stored ?? "";
          setAddress(stored ?? "");
        }
      },
      (reason: unknown) => {
        if (!controller.signal.aborted) {
          setNote(`The contact address could not be loaded. ${reasonOf(reason)}`);
        }
      },
    );
    return () => controller.abort();
  }, []);

  const save = async () => {
    const typed = typedRef.current.trim();
    if (typed === storedRef.current) {
      return;
    }
    try {
      const saved = (await saveContact(typed)) ?? "";
      storedRef.current = saved;
      if (typedRef.current.trim() === typed) {
        typedRef.current = saved;
        setAddress(saved);
      }
      setProblem(undefined);
      setNote(saved ? "Contact address saved." : "Contact address removed.");
    } catch (reason: unknown) {
      const refused = fieldProblems(reason).address;
      setProblem(refused);
      setNote(
        refused ? null : `The contact address could not be saved. ${reasonOf(reason)}`,
      );
    }
  };

  return {
    address,
    setAddress: (typed) => {
      touchedRef.current = true;
      typedRef.current = typed;
      setAddress(typed);
      setProblem(undefined);
      setNote(null);
    },
    problem,
    note,
    save: () => {
      savingRef.current = savingRef.current.then(save);
    },
  };
}

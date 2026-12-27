import { useEffect, useRef, useState } from "react";
import { requestContact, saveContact } from "@/features/lookup/sources/contactApi";
import { useSaveQueue } from "@/features/lookup/useSaveQueue";
import { reasonOf } from "@/lib/requestErrors";

export interface Contact {
  /** Empty when there is none, and null until it is known. */
  address: string | null;
  loadError: string | null;
  /** Store an address, or remove it when it is empty. Rejects when that fails. */
  save: (address: string) => Promise<void>;
}

/** The contact address that some sources receive. */
export function useContact(
  /** Another address was stored, which is empty when it was removed. */
  onSaved: (address: string) => void,
): Contact {
  const [address, setAddress] = useState<string | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  // As it is now, for a save that waits for the one before.
  const addressRef = useRef(address);
  const queue = useSaveQueue();

  const keep = (stored: string) => {
    addressRef.current = stored;
    setAddress(stored);
    setLoadError(null);
  };

  useEffect(() => {
    const controller = new AbortController();
    // Saving waits for it, so that it never brings an older address back.
    void queue(async () => {
      try {
        keep((await requestContact(controller.signal)) ?? "");
      } catch (reason: unknown) {
        if (!controller.signal.aborted) {
          setLoadError(reasonOf(reason));
        }
      }
    });
    return () => controller.abort();
  }, []);

  return {
    address,
    loadError,
    save: (typed) =>
      queue(async () => {
        if (typed !== addressRef.current) {
          const stored = (await saveContact(typed)) ?? "";
          keep(stored);
          onSaved(stored);
        }
      }),
  };
}

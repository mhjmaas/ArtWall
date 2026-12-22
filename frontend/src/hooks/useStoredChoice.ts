import { useState } from "react";

/** Something chosen on this device, which is there again on the next visit. */
export function useStoredChoice<T>(
  key: string,
  /** Make sense of what is stored, which is null when nothing is. */
  read: (stored: string | null) => T,
): [T, (choice: T) => void] {
  const [choice, setChoice] = useState(() => {
    let stored: string | null = null;
    try {
      stored = window.localStorage.getItem(key);
    } catch {
      // Where a browser blocks its storage, nothing is.
    }
    return read(stored);
  });
  const choose = (chosen: T) => {
    setChoice(chosen);
    try {
      window.localStorage.setItem(key, String(chosen));
    } catch {
      // The choice then lasts until the page is closed.
    }
  };
  return [choice, choose];
}

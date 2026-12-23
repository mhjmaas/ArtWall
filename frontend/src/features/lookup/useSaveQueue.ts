import { useRef } from "react";

/** Does one save after the other, and returns what each of them returns. */
export type SaveQueue = <Answer>(
  save: () => Promise<Answer>,
) => Promise<Answer>;

/**
 * Save things that belong together one at a time, in the order in which the user
 * changed them, so that the last one is what stays. A save starts only when the ones
 * before it are over, so what it is to compare with is as it is stored by then.
 */
export function useSaveQueue(): SaveQueue {
  const lastRef = useRef<Promise<unknown>>(Promise.resolve());
  return (save) => {
    const saving = lastRef.current.then(save);
    // The one that asked for it hears why it failed, and the next one goes on.
    lastRef.current = saving.catch(() => undefined);
    return saving;
  };
}

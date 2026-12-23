import { useRef, useState } from "react";
import { useUnsavedGuard, type UnsavedGuard } from "@/hooks/useUnsavedGuard";
import type { SetupLevel } from "./parts";

export interface WaysOut {
  guard: UnsavedGuard;
  /** The number of changes that are not stored. */
  unsaved: number;
  /** Go somewhere else once nothing is lost by that. The control is what was pressed. */
  leave: (control: string, go: () => void) => void;
  /** The control that waits for changes to be saved, when that takes long. */
  busy: string | null;
  /** Counts how often the user had to stay because of a field. */
  stays: number;
}

/**
 * Keep the ways out of a level from losing what is not stored. What is saved by leaving
 * it is saved first, and the user goes on once it is. What was not accepted before, and
 * what is saved by hand, is asked about.
 */
export function useWaysOut(
  level: SetupLevel | undefined,
  onClose: () => void,
): WaysOut {
  const { work, fields } = level ?? {};
  const changes = work?.changes ?? 0;
  const unsaved = changes + (fields?.unsaved ?? 0);
  // They may change while the fields are saved.
  const changesRef = useRef(changes);
  changesRef.current = changes;
  const [stays, setStays] = useState(0);
  const [pressed, setPressed] = useState<string | null>(null);

  const guard = useUnsavedGuard(unsaved > 0, onClose, {
    settle:
      fields &&
      (async () => {
        const settled = await fields.settle();
        if (settled === "stopped") {
          setStays((count) => count + 1);
          return "stay";
        }
        return settled === "stored" && changesRef.current === 0 ? "go" : "ask";
      }),
  });

  return {
    guard,
    unsaved,
    leave: (control, go) => {
      if (!work?.saving) {
        setPressed(control);
        guard.requestInstead(go);
      }
    },
    busy: guard.waiting ? pressed : null,
    stays,
  };
}

import type { Ref } from "react";
import { KINDS, type Kind } from "@/lib/completeArtwork";
import { kindName } from "@/lib/curation";

interface MarkChoiceProps {
  /** What the folder holds, or null when nothing tells that yet. */
  kind: Kind | null;
  /** The folder around it tells that. */
  follows: boolean;
  onPress: (kind: Kind) => void;
  /** The user has to choose, and did not. */
  wrong?: boolean;
  unavailable?: boolean;
  ref?: Ref<HTMLDivElement>;
  "aria-label"?: string;
  "aria-labelledby"?: string;
  "aria-describedby"?: string;
}

/** The choice of what a folder holds. */
export default function MarkChoice({
  kind: held,
  follows,
  onPress,
  wrong = false,
  unavailable = false,
  ref,
  ...words
}: MarkChoiceProps) {
  return (
    <div
      {...words}
      ref={ref}
      className="mark-choice"
      role="group"
      data-wrong={wrong || undefined}
    >
      {KINDS.map(({ id: kind }) => {
        const chosen = held === kind;
        const followed = chosen && follows;
        return (
          <button
            key={kind}
            type="button"
            aria-pressed={chosen}
            aria-disabled={unavailable || undefined}
            data-followed={followed || undefined}
            aria-label={
              followed ? `${kindName(kind)}, as the folder around it` : undefined
            }
            onClick={() => {
              if (!unavailable) {
                onPress(kind);
              }
            }}
          >
            {kindName(kind)}
          </button>
        );
      })}
    </div>
  );
}

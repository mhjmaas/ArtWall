import type { Ref } from "react";
import { useMessages } from "@/hooks/useMessages";
import { KINDS, type Kind } from "@/lib/completeArtwork";
import { sharedMessages, type SharedMessages } from "@/lib/language/messages";

interface MarkChoiceProps {
  /** What it is chosen for: a folder holds many pictures, and a picture is one. */
  of?: keyof SharedMessages["markChoice"];
  /** What it is, or null when nothing tells that yet. */
  kind: Kind | null;
  /** The folder around it tells that, and not the user. */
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

/** The choice of what a folder holds, or of what a picture is. */
export default function MarkChoice({
  of = "folder",
  kind: held,
  follows,
  onPress,
  wrong = false,
  unavailable = false,
  ref,
  ...names
}: MarkChoiceProps) {
  const words = useMessages(sharedMessages).markChoice[of];
  return (
    <div
      {...names}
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
              followed ? words.follows(words.kinds[kind]) : undefined
            }
            onClick={() => {
              if (!unavailable) {
                onPress(kind);
              }
            }}
          >
            {words.kinds[kind]}
          </button>
        );
      })}
    </div>
  );
}

import type { Ref } from "react";
import { KINDS, type Kind } from "@/lib/completeArtwork";
import { kindName } from "@/lib/curation";

/** What it is chosen for: a folder holds many pictures, and a picture is one. */
const WORDS = {
  folder: { nameOf: kindName, followed: "as the folder around it" },
  picture: {
    nameOf: (kind: Kind) => KINDS.find(({ id }) => id === kind)?.name ?? kind,
    followed: "as its folder",
  },
};

interface MarkChoiceProps {
  of?: keyof typeof WORDS;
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
  ...words
}: MarkChoiceProps) {
  const { nameOf, followed: followedWords } = WORDS[of];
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
              followed ? `${nameOf(kind)}, ${followedWords}` : undefined
            }
            onClick={() => {
              if (!unavailable) {
                onPress(kind);
              }
            }}
          >
            {nameOf(kind)}
          </button>
        );
      })}
    </div>
  );
}

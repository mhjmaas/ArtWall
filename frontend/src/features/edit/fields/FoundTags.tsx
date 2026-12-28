import { useRef, useState, type MouseEvent } from "react";
import { useMessages } from "@/hooks/useMessages";
import { messages } from "@/features/edit/messages";
import { pressAway } from "@/lib/pressAway";

// Sources can have dozens, the most useful ones first.
const FIRST_SHOWN = 12;

interface FoundTagsProps {
  tags: string[];
  saving: boolean;
  onAdd: (tag: string) => void;
}

/** The tags of the chosen result, to add one at a time. */
export default function FoundTags({ tags, saving, onAdd }: FoundTagsProps) {
  const words = useMessages(messages).foundTags;
  const [all, setAll] = useState(false);
  const boxRef = useRef<HTMLDivElement>(null);
  const shown = all ? tags : tags.slice(0, FIRST_SHOWN);
  const act =
    (index: number, action: () => void) =>
    (event: MouseEvent<HTMLButtonElement>) =>
      pressAway(event, action, () => {
        const buttons = boxRef.current?.querySelectorAll("button");
        return buttons?.[index] ?? buttons?.[index - 1] ?? boxRef.current;
      });

  return (
    <div
      ref={boxRef}
      className="outline-none"
      role="group"
      aria-label={words.name}
      tabIndex={-1}
    >
      {tags.length > 0 && (
        <div className="found-value found-tags">
          {shown.map((tag, index) => (
            <button
              key={tag}
              type="button"
              className="found-action"
              aria-label={words.add(tag)}
              aria-disabled={saving}
              onClick={act(index, () => onAdd(tag))}
            >
              + {tag}
            </button>
          ))}
          {shown.length < tags.length && (
            <button
              type="button"
              className="found-action"
              onClick={act(FIRST_SHOWN, () => setAll(true))}
            >
              {words.showAll(tags.length)}
            </button>
          )}
        </div>
      )}
    </div>
  );
}

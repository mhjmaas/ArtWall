import { useRef, type Ref } from "react";
import { ChevronIcon } from "@/components/icons";
import { useMessages } from "@/hooks/useMessages";
import type { Side } from "@/lib/motion";
import { messages } from "./messages";
import type { SetupPart } from "./parts";
import { useInkGlide } from "./useInkGlide";

interface SetupMenuProps {
  parts: SetupPart[];
  /** Stands beside the menu. Null where the menu has the page for itself, and each
   * row leads a level deeper. */
  openId: string | null;
  from: Side | null;
  /** The part that opens once what was changed is saved. */
  busyId: string | null;
  /** Its heading, where nothing else is open. */
  titleRef: Ref<HTMLHeadingElement> | null;
  onOpen: (id: string) => void;
}

/** The parts of Settings, each with its name and a note. */
export default function SetupMenu({
  parts,
  openId,
  from,
  busyId,
  titleRef,
  onOpen,
}: SetupMenuProps) {
  const words = useMessages(messages);
  const listRef = useRef<HTMLUListElement>(null);
  useInkGlide(listRef, openId);

  return (
    <nav className="setup-nav label-card" aria-label={words.name}>
      <div className="setup-words card-words" data-from={from ?? undefined}>
        <h1 ref={titleRef} tabIndex={-1}>
          {words.name}
        </h1>
        <ul ref={listRef}>
          {parts.map(({ id, name, note }) => (
            <li key={id} data-open={id === openId || undefined}>
              <button
                type="button"
                className="setup-pick"
                aria-current={id === openId ? "page" : undefined}
                aria-busy={id === busyId}
                data-part={id}
                onClick={() => onOpen(id)}
              >
                <span className="setup-pick-words">
                  <b>{name}</b>
                  <span>{note}</span>
                </span>
                {openId === null && <ChevronIcon />}
              </button>
            </li>
          ))}
        </ul>
      </div>
    </nav>
  );
}

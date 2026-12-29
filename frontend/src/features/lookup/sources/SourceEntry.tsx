import { useId, type ReactNode } from "react";
import { ChevronIcon } from "@/components/icons";
import { useMessages } from "@/hooks/useMessages";
import { messages } from "./messages";

interface SourceEntryProps {
  /** The level that it opens. */
  level: string;
  name: string;
  /** What it is good for. */
  line: string;
  /** It cannot work before the user has set it up. */
  toSetUp?: boolean;
  /** Its switch. */
  children?: ReactNode;
  icon?: ReactNode;
  onOpen: (level: string) => void;
}

/** One entry of the overview. All of it opens what it is about, except its switch. */
export default function SourceEntry({
  level,
  name,
  line,
  toSetUp = false,
  children,
  icon = <ChevronIcon />,
  onOpen,
}: SourceEntryProps) {
  const words = useMessages(messages);
  const id = useId();
  return (
    <li className="source-entry">
      <button
        type="button"
        className="source-open"
        aria-labelledby={`${id}-name`}
        aria-describedby={`${id}-line${toSetUp ? ` ${id}-todo` : ""}`}
        data-level={level}
        onClick={() => onOpen(level)}
      >
        <b id={`${id}-name`}>{name}</b>
        <small id={`${id}-line`}>{line}</small>
      </button>
      {toSetUp ? (
        <span id={`${id}-todo`} className="source-todo">
          {words.setUp}
        </span>
      ) : (
        children
      )}
      {icon}
    </li>
  );
}

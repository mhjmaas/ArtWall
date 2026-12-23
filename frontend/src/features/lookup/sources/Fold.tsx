import { useId, type ReactNode } from "react";

interface FoldProps {
  name: string;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  children: ReactNode;
}

/** Settings of a source that few users need, behind their name. */
export default function Fold({
  name,
  open,
  onOpenChange,
  children,
}: FoldProps) {
  const id = useId();
  return (
    <div>
      <button
        type="button"
        className="source-more"
        aria-expanded={open}
        aria-controls={id}
        onClick={() => onOpenChange(!open)}
      >
        {name}
        <svg
          viewBox="0 0 16 16"
          className="size-3.5"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          aria-hidden="true"
        >
          <path d="M2 5l6 6 6-6" />
        </svg>
      </button>
      <div id={id} hidden={!open}>
        {/* Also there while it is folded, for the button that saves what is in it. */}
        {children}
      </div>
    </div>
  );
}

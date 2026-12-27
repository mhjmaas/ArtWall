import type { RefObject } from "react";
import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";
import { messages } from "./messages";
import type { Original } from "./useOriginal";

interface OriginalProblemProps {
  original: Original;
  /** What the problem is about. */
  mainRef: RefObject<HTMLElement | null>;
}

/** Tells that the picture itself cannot be shown. */
export default function OriginalProblem({
  original,
  mainRef,
}: OriginalProblemProps) {
  const { originalNotLoaded } = useMessages(messages);
  const { tryAgain } = useMessages(sharedMessages);
  if (original.state !== "unavailable") {
    return null;
  }
  return (
    <div role="alert" className="label-card flex-none px-6.5 py-4">
      <p className="m-0">{originalNotLoaded}</p>
      <button
        type="button"
        className="text-link"
        onClick={() => {
          // This button goes away, so the focus moves to what it is about.
          mainRef.current?.focus();
          original.retry();
        }}
      >
        {tryAgain}
      </button>
    </div>
  );
}

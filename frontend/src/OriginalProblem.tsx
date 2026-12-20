import type { RefObject } from "react";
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
  if (original.state !== "unavailable") {
    return null;
  }
  return (
    <div role="alert" className="label-card flex-none px-6.5 py-4">
      <p className="m-0">
        The original could not be loaded. It may be too large, unsupported, or
        corrupt.
      </p>
      <button
        type="button"
        className="text-link"
        onClick={() => {
          // This button goes away, so the focus moves to what it is about.
          mainRef.current?.focus();
          original.retry();
        }}
      >
        Try again
      </button>
    </div>
  );
}

import { useRef } from "react";
import CheckMark from "./CheckMark";

interface ConnectionBoxProps {
  state: "none" | "busy" | "connected" | "trouble";
  title: string;
  more?: string;
  /** Names the words, for the fields that they are about. */
  wordsId?: string;
  /** Offered while there is trouble. */
  onTryAgain?: () => void;
  /** What the button for that says. */
  tryAgain?: string;
}

/** Whether Artwall is connected to something that the user set up, and what to do
 * when it is not. */
export default function ConnectionBox({
  state,
  title,
  more,
  wordsId,
  onTryAgain,
  tryAgain = "Try again",
}: ConnectionBoxProps) {
  const boxRef = useRef<HTMLDivElement>(null);
  const trouble = state === "trouble";
  return (
    <div
      ref={boxRef}
      tabIndex={-1}
      className="connection-box"
      data-trouble={trouble || undefined}
    >
      {state === "busy" ? (
        <span className="connection-ring" aria-hidden="true" />
      ) : trouble ? (
        <span className="connection-bang" aria-hidden="true">
          !
        </span>
      ) : (
        <CheckMark checked={state === "connected"} />
      )}
      {/* Always there, so that a change in it is announced. */}
      <div id={wordsId} role="status">
        <b>{title}</b> {more && <small>{more}</small>}
      </div>
      {trouble && onTryAgain && (
        <button
          type="button"
          className="text-link"
          onClick={() => {
            // The button goes away while it tries.
            boxRef.current?.focus();
            onTryAgain();
          }}
        >
          {tryAgain}
        </button>
      )}
    </div>
  );
}

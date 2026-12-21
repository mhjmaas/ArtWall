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
  /** Another thing to do about it, in any state. The next step is a button. */
  action?: { label: string; next?: boolean; onPress: () => void };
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
  action = state === "trouble" && onTryAgain
    ? { label: tryAgain, onPress: onTryAgain }
    : undefined,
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
      <div id={wordsId} role="status" className="connection-words">
        <b>{title}</b> {more && <small>{more}</small>}
      </div>
      {action && (
        <button
          type="button"
          className={action.next ? "button button-filled" : "text-link"}
          onClick={() => {
            // The button goes away while it tries.
            boxRef.current?.focus();
            action.onPress();
          }}
        >
          {action.label}
        </button>
      )}
    </div>
  );
}

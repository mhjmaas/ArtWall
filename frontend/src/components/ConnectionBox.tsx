import { useRef } from "react";
import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";
import CheckMark from "./CheckMark";

interface ConnectionBoxProps {
  state: "none" | "busy" | "connected" | "trouble";
  title: string;
  more?: string;
  /** Names the words, for the fields that they are about. */
  wordsId?: string;
  /** Offered while there is trouble. */
  onTryAgain?: () => void;
  /** What the button for that says, when it is more than to try again. */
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
  tryAgain,
  action,
}: ConnectionBoxProps) {
  const shared = useMessages(sharedMessages);
  const boxRef = useRef<HTMLDivElement>(null);
  const trouble = state === "trouble";
  const offered =
    action ??
    (trouble && onTryAgain
      ? { label: tryAgain ?? shared.tryAgain, next: false, onPress: onTryAgain }
      : null);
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
      {offered && (
        <button
          type="button"
          className={offered.next ? "button button-filled" : "text-link"}
          onClick={() => {
            // The button goes away while it tries.
            boxRef.current?.focus();
            offered.onPress();
          }}
        >
          {offered.label}
        </button>
      )}
    </div>
  );
}

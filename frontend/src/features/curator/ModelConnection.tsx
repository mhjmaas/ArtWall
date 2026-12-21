import { useRef } from "react";
import CheckMark from "./CheckMark";
import { linkWords, type ModelLink } from "./modelLink";

interface ModelConnectionProps {
  /** Names the words, for the field that they are about. */
  wordsId: string;
  link: ModelLink;
  onTryAgain: () => void;
}

/** Whether Artwall is connected to the address, and what to do when it is not. */
export default function ModelConnection({
  wordsId,
  link,
  onTryAgain,
}: ModelConnectionProps) {
  const boxRef = useRef<HTMLDivElement>(null);
  const { title, more } = linkWords(link);
  const trouble = link.state === "trouble";
  return (
    <div
      ref={boxRef}
      tabIndex={-1}
      className="model-link"
      data-trouble={trouble || undefined}
    >
      {link.state === "busy" ? (
        <span className="model-ring" aria-hidden="true" />
      ) : trouble ? (
        <span className="model-bang" aria-hidden="true">
          !
        </span>
      ) : (
        <CheckMark checked={link.state === "connected"} />
      )}
      {/* Always there, so that a change in it is announced. */}
      <div id={wordsId} role="status">
        <b>{title}</b> {more && <small>{more}</small>}
      </div>
      {trouble && (
        <button
          type="button"
          className="text-link"
          onClick={() => {
            // The button goes away while it tries.
            boxRef.current?.focus();
            onTryAgain();
          }}
        >
          Try again
        </button>
      )}
    </div>
  );
}

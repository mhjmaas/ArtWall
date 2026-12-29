import type { Ref } from "react";
import { messages } from "@/features/wall/messages";
import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";

interface RescanButtonProps {
  /** A scan runs, which a ring shows. */
  scanning: boolean;
  /** The wall may not have everything, so the button says in words what to do. */
  needed: boolean;
  unavailable: boolean;
  onRescan: () => void;
  ref: Ref<HTMLButtonElement>;
}

/** Scans the art root again. It is rarely needed, so it is an icon until it is. One
 * button in all its forms, because another one would drop the keyboard focus. */
export default function RescanButton({
  scanning,
  needed,
  unavailable,
  onRescan,
  ref,
}: RescanButtonProps) {
  const { catalog } = useMessages(messages);
  const { rescan } = useMessages(sharedMessages).wall;
  const inWords = needed && !scanning;
  return (
    <button
      ref={ref}
      type="button"
      className={inWords ? "text-link" : "button button-icon menu-rescan"}
      aria-label={rescan}
      title={rescan}
      // Not really disabled, for the focus as well.
      aria-disabled={unavailable}
      data-scanning={scanning || undefined}
      onClick={() => {
        if (!unavailable) {
          onRescan();
        }
      }}
    >
      {inWords && catalog.rescan}
      {scanning && <span className="connection-ring" aria-hidden="true" />}
      {!inWords && !scanning && (
        <svg
          viewBox="0 0 20 20"
          className="size-5"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          aria-hidden="true"
        >
          <path d="M16.5 10a6.5 6.5 0 1 1-2-4.7M16.5 2v4h-4" />
        </svg>
      )}
    </button>
  );
}

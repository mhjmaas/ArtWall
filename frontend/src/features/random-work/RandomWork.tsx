import { useLayoutEffect, useRef } from "react";
import IconButton from "@/components/IconButton";
import type { RandomWork } from "./useRandomWork";
import { ErrorNotice } from "@/components/WallMessage";

interface RandomProps {
  random: RandomWork;
}

/** Open a random work, as an icon on the ledge. */
export function RandomIconButton({ random }: RandomProps) {
  return (
    <IconButton
      name="Random work"
      unavailable={random.reason !== null}
      reason={random.reason}
      onPress={random.open}
      size={22}
    >
      <path d="M2 6h4l9 10h5M2 16h4l2.5-2.8M12.5 8.8L15 6h5M17 3l3 3-3 3M17 13l3 3-3 3" />
    </IconButton>
  );
}

function RandomTextButton({
  random,
  label,
  className,
}: RandomProps & { label: string; className: string }) {
  const unavailable = random.reason !== null;
  return (
    <button
      type="button"
      className={`button ${className}`}
      aria-disabled={unavailable}
      title={random.reason ?? undefined}
      onClick={() => {
        if (!unavailable) {
          random.open();
        }
      }}
    >
      {label}
    </button>
  );
}

/** At the end of the detail page's ledge: an icon on tablets, words from 1200px. */
export function RandomLedgeButton({ random }: RandomProps) {
  const areaRef = useRef<HTMLDivElement>(null);
  useLayoutEffect(() => {
    if (random.takesFocus) {
      // Only the one that shows can take it.
      for (const button of areaRef.current?.querySelectorAll("button") ?? []) {
        button.focus({ preventScroll: true });
      }
    }
  }, []);
  return (
    <div ref={areaRef} className="contents">
      <span className="max-sm:hidden min-[75rem]:hidden">
        <RandomIconButton random={random} />
      </span>
      <RandomTextButton
        random={random}
        label="Random work"
        className="max-[75rem]:hidden"
      />
    </div>
  );
}

/** In the menu, where the ledge has no room. */
export function RandomMenuSection({ random }: RandomProps) {
  const note = random.reason ?? random.error;
  return (
    <div className="menu-section">
      {note && <p className="menu-note">{note}</p>}
      <RandomTextButton
        random={random}
        label="Open a random work"
        className="w-full"
      />
    </div>
  );
}

/** A small label by the ledge when no work could be chosen. */
export function RandomNotice({
  random,
  className,
  onRetry,
}: RandomProps & { className: string; onRetry?: () => void }) {
  return (
    random.error && (
      <ErrorNotice
        className={className}
        error={random.error}
        retry={{ label: "Try again", run: onRetry ?? random.open }}
      />
    )
  );
}

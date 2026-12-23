import { useCallback, useEffect, useRef, useState } from "react";
import MissingWorks from "./MissingWorks";
import { MenuSection } from "./WallMenu";
import {
  CHANGING,
  isScanning,
  scanProgress,
  worksLabel,
  type WallState,
} from "@/lib/wallState";

const MINUTE = 60_000;
const UNITS = [
  ["day", 24 * 60 * MINUTE],
  ["hour", 60 * MINUTE],
  ["minute", MINUTE],
] as const;
const AGO = new Intl.RelativeTimeFormat("en", { numeric: "auto" });

/** Say how long ago something was, as in "12 minutes ago". */
function timeAgo(at: number, now: number): string {
  for (const [unit, length] of UNITS) {
    const count = Math.floor((now - at) / length);
    if (count >= 1) {
      return AGO.format(-count, unit);
    }
  }
  // Also when the clock of this device runs behind.
  return "just now";
}

function useNow(): number {
  const [now, setNow] = useState(Date.now);
  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), MINUTE / 2);
    return () => window.clearInterval(timer);
  }, []);
  return now;
}

/** What the last scan of the art root has to say, if not all is well. */
function currentNote(state: WallState): string | null {
  if (state.disconnected) {
    return "Artwall cannot be reached.";
  }
  if (isScanning(state)) {
    return ["Looking through your art folder…", scanProgress(state)]
      .filter(Boolean)
      .join(" ");
  }
  return state.changing ? CHANGING : state.scanError;
}

const STALENESS = {
  behind: "Changes in your art folder may not be on the wall yet.",
  unwatched:
    "Artwall cannot notice changes in your art folder at the moment. Rescan after you change something there.",
};

interface CatalogStatusProps {
  state: WallState;
  onRescan: () => void;
}

/** The size and age of the catalog, a way to scan the art root again, and what is
 * missing from it. */
export default function CatalogStatus({ state, onRescan }: CatalogStatusProps) {
  const now = useNow();
  const rescanRef = useRef<HTMLButtonElement>(null);
  const focusRescan = useCallback(() => rescanRef.current?.focus(), []);
  const { lastScan } = state;
  const count = lastScan?.count ?? state.catalogTotal;
  const facts = [
    count !== null && worksLabel(count),
    lastScan && `checked ${timeAgo(lastScan.at, now)}`,
  ].filter(Boolean);
  const note = currentNote(state);
  const unavailable = state.disconnected || isScanning(state);

  return (
    <MenuSection title="Catalog">
      {facts.length > 0 && <p>{facts.join(", ")}</p>}
      {note && <p className="menu-note">{note}</p>}
      {state.staleness && (
        <p className="menu-note">{STALENESS[state.staleness]}</p>
      )}
      {/* Not really disabled, because that would drop the keyboard focus. */}
      <button
        ref={rescanRef}
        type="button"
        className="button w-full"
        aria-disabled={unavailable}
        onClick={() => {
          if (!unavailable) {
            onRescan();
          }
        }}
      >
        Rescan art
      </button>
      <MissingWorks
        missing={state.missing}
        disconnected={state.disconnected}
        onGone={focusRescan}
      />
    </MenuSection>
  );
}

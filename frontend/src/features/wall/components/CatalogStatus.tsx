import { useCallback, useEffect, useRef, useState } from "react";
import MissingWorks from "./MissingWorks";
import RescanButton from "./RescanButton";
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
const AGO = new Intl.RelativeTimeFormat("en-GB", { numeric: "auto" });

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

const STALENESS = {
  behind: "Changes in your art folder may not be on the wall yet.",
  unwatched:
    "Artwall cannot notice changes in your art folder at the moment. Rescan after you change something there.",
};

/** What is not as it should be, or not yet, in the order in which it matters. */
function currentNotes(state: WallState): string[] {
  const { disconnected, changing, scanError, staleness } = state;
  let note = changing ? CHANGING : scanError;
  if (disconnected) {
    note = "Artwall cannot be reached.";
  }
  return [note, staleness && STALENESS[staleness]].filter(
    (words) => words !== null,
  );
}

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
  const { lastScan, disconnected } = state;
  const count = lastScan?.count ?? state.catalogTotal;
  const scanning = isScanning(state) && !disconnected;
  const notes = scanning ? [] : currentNotes(state);
  let line = lastScan && `Checked ${timeAgo(lastScan.at, now)}`;
  if (scanning) {
    line = scanProgress(state) || "Looking through your art folder…";
  }

  return (
    <div className="menu-part">
      <div className="menu-row">
        <div className="menu-words">
          <b>{count === null ? "Your art" : worksLabel(count)}</b>
          {notes.length > 0
            ? notes.map((note) => (
                <small key={note} data-trouble>
                  {note}
                </small>
              ))
            : line && <small>{line}</small>}
        </div>
        <RescanButton
          ref={rescanRef}
          scanning={scanning}
          needed={state.staleness !== null || state.scanError !== null}
          unavailable={scanning || disconnected}
          onRescan={onRescan}
        />
      </div>
      <MissingWorks
        missing={state.missing}
        disconnected={disconnected}
        onGone={focusRescan}
      />
    </div>
  );
}

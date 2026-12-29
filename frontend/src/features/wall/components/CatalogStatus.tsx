import { useCallback, useEffect, useRef, useState } from "react";
import MissingWorks from "./MissingWorks";
import RescanButton from "./RescanButton";
import { messages, type WallWords } from "@/features/wall/messages";
import { useMessages } from "@/hooks/useMessages";
import { sharedMessages, type SharedMessages } from "@/lib/language/messages";
import { scanProblemText } from "@/lib/wallProblems";
import { isScanning, type WallState } from "@/lib/wallState";

const MINUTE = 60_000;
const UNITS = [
  ["day", 24 * 60 * MINUTE],
  ["hour", 60 * MINUTE],
  ["minute", MINUTE],
] as const;

type CatalogWords = WallWords["catalog"];

/** Say how long ago the art was looked through, as in "Checked 12 minutes ago". */
function checkedWords(at: number, now: number, words: CatalogWords): string {
  for (const [unit, length] of UNITS) {
    const count = Math.floor((now - at) / length);
    if (count >= 1) {
      return words.checked(count, unit);
    }
  }
  // Also when the clock of this device runs behind.
  return words.checkedJustNow;
}

function useNow(): number {
  const [now, setNow] = useState(Date.now);
  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), MINUTE / 2);
    return () => window.clearInterval(timer);
  }, []);
  return now;
}

/** What is not as it should be, or not yet, in the order in which it matters. */
function currentNotes(
  state: WallState,
  catalog: CatalogWords,
  words: SharedMessages,
): string[] {
  const { disconnected, changing, scanProblem, staleness } = state;
  let note = scanProblem && scanProblemText(scanProblem, words);
  if (changing) {
    note = words.wall.scan.steps.changing;
  }
  if (disconnected) {
    note = words.wall.unreachable.sentence;
  }
  return [note, staleness && catalog[staleness]].filter(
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
  const { catalog } = useMessages(messages);
  const words = useMessages(sharedMessages);
  const now = useNow();
  const rescanRef = useRef<HTMLButtonElement>(null);
  const focusRescan = useCallback(() => rescanRef.current?.focus(), []);
  const { lastScan, disconnected } = state;
  const count = lastScan?.count ?? state.catalogTotal;
  const scanning = isScanning(state) && !disconnected;
  const notes = scanning ? [] : currentNotes(state, catalog, words);
  let line = lastScan && checkedWords(lastScan.at, now, catalog);
  if (scanning) {
    line =
      state.scanned > 0
        ? words.wall.scan.soFar(state.scanned)
        : catalog.scanning;
  }

  return (
    <div className="menu-part">
      <div className="menu-row">
        <div className="menu-words">
          <b>{count === null ? catalog.yourArt : words.works(count)}</b>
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
          needed={state.staleness !== null || state.scanProblem !== null}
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

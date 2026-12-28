import { useCallback, useEffect, useRef, type RefObject } from "react";
import { useLanguage } from "@/hooks/useLanguage";
import { openEvents } from "@/lib/api";
import { asError, RequestError } from "@/lib/requestErrors";
import { parseScanStatus, requestRescan, type ScanStatus } from "@/lib/scanApi";
import { isTold } from "@/lib/told";
import {
  scanStepOf,
  type ScanProblem,
  type WallState,
} from "@/lib/wallState";

const RECONNECT_MS = 3000;

function stalenessOf(status: ScanStatus): WallState["staleness"] {
  if (!status.stale) {
    return null;
  }
  return status.watch_error === null ? "behind" : "unwatched";
}

/** Why a scan that was asked for failed. */
function failedScan(error: RequestError): ScanProblem {
  return isTold(error.detail)
    ? { why: "told", told: error.detail }
    : { why: "not-completed", error };
}

/**
 * Follow the scans of the art root, load the wall again for each snapshot that they
 * or an edit publish, and return a way to scan now. The events tell the language of
 * Artwall too, which the whole page follows.
 */
export function useScans(
  stateRef: RefObject<WallState>,
  update: (change: Partial<WallState>) => void,
  reload: () => Promise<void>,
  followSnapshot: (snapshot: number) => Promise<void>,
  /** Everything is about to get its names in another language. */
  onOtherLanguage: () => void,
): () => Promise<void> {
  const { told: toldLanguage } = useLanguage();
  const shownRef = useRef<number | null>(null);
  const languageRef = useRef<string | null>(null);

  // The events and the answer to a request both tell of the same snapshot.
  const showSnapshot = useCallback(
    async (snapshot: number) => {
      if (snapshot !== shownRef.current) {
        shownRef.current = snapshot;
        // A saved edit has shown its own already.
        if (snapshot !== stateRef.current.snapshot) {
          await followSnapshot(snapshot);
        }
      }
    },
    [stateRef, followSnapshot],
  );

  useEffect(() => {
    let source: EventSource;
    let reconnectTimer: number | undefined;

    const follow = (event: MessageEvent<string>) => {
      const status = parseScanStatus(JSON.parse(event.data));
      const { committed_at: committedAt, count, snapshot } = status;
      if ((languageRef.current ?? status.language) !== status.language) {
        onOtherLanguage();
      }
      languageRef.current = status.language;
      toldLanguage(status.language);
      update({
        scanning: status.status === "queued" || status.status === "scanning",
        changing: status.changing,
        scanned: status.scanned,
        scanStep: scanStepOf(status),
        scanProblem: status.error ? { why: "told", told: status.error } : null,
        staleness: stalenessOf(status),
        lastScan:
          committedAt === null ? null : { count, at: committedAt * 1000 },
        missing: { works: status.missing, copies: status.missing_copies },
      });
      // Whatever came after it, such as a failed scan while this device slept.
      if (snapshot !== null) {
        void showSnapshot(snapshot);
      }
    };

    const connect = () => {
      source = openEvents("/api/scan/events");
      source.onopen = () => {
        const { disconnected, loadProblem, loading } = stateRef.current;
        update({ disconnected: false });
        // What was asked for while nobody answered may still fail.
        if (loadProblem || (disconnected && loading)) {
          void reload();
        }
      };
      source.onmessage = (event: MessageEvent<string>) => {
        try {
          follow(event);
        } catch (error: unknown) {
          update({ scanProblem: { why: "unclear", error: asError(error) } });
        }
      };
      source.onerror = () => {
        update({
          disconnected: true,
          scanning: false,
          changing: false,
          scanStep: { step: "unreachable" },
        });
        // Browsers try again by themselves, unless something else answered.
        if (source.readyState === EventSource.CLOSED) {
          reconnectTimer = window.setTimeout(connect, RECONNECT_MS);
        }
      };
    };
    connect();

    return () => {
      window.clearTimeout(reconnectTimer);
      source.close();
    };
  }, [stateRef, update, reload, showSnapshot, onOtherLanguage, toldLanguage]);

  return async () => {
    if (stateRef.current.rescanning) {
      return;
    }
    update({
      rescanning: true,
      scanned: 0,
      scanStep: { step: "scanning" },
      scanProblem: null,
    });
    try {
      const {
        count,
        committed_at: committedAt,
        snapshot,
      } = await requestRescan();
      update({
        scanStep: { step: "completed", count },
        lastScan: { count, at: committedAt * 1000 },
      });
      await showSnapshot(snapshot);
    } catch (error: unknown) {
      if (!(error instanceof RequestError)) {
        // Nobody answered, so the scan may go on. The events will tell.
        update({
          scanStep: { step: "unreachable" },
          scanProblem: { why: "not-started" },
        });
        return;
      }
      update({
        scanStep: { step: "failed" },
        // The events may have said why already.
        scanProblem: stateRef.current.scanProblem ?? failedScan(error),
      });
    } finally {
      update({ rescanning: false });
    }
  };
}

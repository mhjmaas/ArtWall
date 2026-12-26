import { useEffect, useState } from "react";
import { openEvents } from "@/lib/api";
import { parseScanStatus } from "@/lib/scanApi";

const RECONNECT_MS = 3000;

export interface FirstScan {
  /** The first scan goes on, so that there are no folders to mark yet. */
  running: boolean;
  /** The pictures that the running scan has found so far. */
  found: number;
  /** The pictures in the catalog. */
  count: number;
  /** A scan went well and found nothing, and nothing is missing either. */
  isEmpty: boolean;
  /** Goes up with every change of the catalog. */
  snapshot: number | null;
}

/** Follow the scans of the art root, to tell whether the first one goes on.
 * Null until that is known. */
export function useFirstScan(): FirstScan | null {
  const [scan, setScan] = useState<FirstScan | null>(null);

  useEffect(() => {
    let source: EventSource;
    let reconnectTimer: number | undefined;
    // While a scan goes on, it is not known whether what made the last one fail is over.
    let hasFailed: boolean | null = null;
    const connect = () => {
      source = openEvents("/api/scan/events");
      source.onmessage = (event: MessageEvent<string>) => {
        let status;
        try {
          status = parseScanStatus(JSON.parse(event.data));
        } catch {
          // Not a status. The next event tells it again.
          return;
        }
        const goesOn =
          status.status === "queued" || status.status === "scanning";
        if (!goesOn) {
          hasFailed = status.status === "failed";
        } else {
          // The page opened meanwhile. After a failure, the catalog is stale.
          hasFailed ??= status.stale;
        }
        setScan({
          running: status.committed_at === null && goesOn,
          found: status.scanned,
          count: status.count,
          isEmpty:
            status.committed_at !== null &&
            !hasFailed &&
            status.count === 0 &&
            status.missing === 0,
          snapshot: status.snapshot,
        });
      };
      source.onerror = () => {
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
  }, []);

  return scan;
}

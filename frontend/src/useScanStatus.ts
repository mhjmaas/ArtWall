import { useCallback, useEffect, useRef, useState } from "react";
import {
  errorMessage,
  parseScanStatus,
  type ScanStatus,
} from "./api";
import { scanStatusLabel } from "./wallState";

function sameScanStatus(
  previous: ScanStatus | null,
  next: ScanStatus,
): boolean {
  return (
    previous !== null &&
    previous.scan_id === next.scan_id &&
    previous.status === next.status &&
    previous.last_trigger === next.last_trigger &&
    previous.error === next.error &&
    previous.committed_at === next.committed_at &&
    previous.count === next.count &&
    previous.scanned === next.scanned &&
    previous.watch_error === next.watch_error
  );
}

export interface ScanStatusUpdate {
  scanning: boolean;
  scanStatus: string;
  error: string | null;
}

interface ScanStatusOptions {
  detailId?: string | null;
  onStatusChange?: (update: ScanStatusUpdate) => void;
}

interface ScanStatusState {
  scanState: ScanStatus | null;
  scanning: boolean;
  error: string | null;
  markCommitHandled: (committedAt: number) => void;
  setCommitPaused: (paused: boolean) => void;
}

export function useScanStatus(
  onCommit: () => void,
  options: ScanStatusOptions = {},
): ScanStatusState {
  const [scanState, setScanState] = useState<ScanStatus | null>(null);
  const [connected, setConnected] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const onCommitRef = useRef(onCommit);
  const onStatusChangeRef = useRef(options.onStatusChange);
  const detailIdRef = useRef(options.detailId);
  const lastHandledCommitRef = useRef<number | null>(null);
  const commitPausedRef = useRef(false);
  const lastUpdateRef = useRef<ScanStatusUpdate | null>(null);
  const scanning =
    connected &&
    (scanState?.status === "queued" || scanState?.status === "scanning");

  useEffect(() => {
    onCommitRef.current = onCommit;
    onStatusChangeRef.current = options.onStatusChange;
    detailIdRef.current = options.detailId;
  }, [onCommit, options.detailId, options.onStatusChange]);

  const markCommitHandled = useCallback((committedAt: number) => {
    lastHandledCommitRef.current = committedAt;
  }, []);
  const setCommitPaused = useCallback((paused: boolean) => {
    commitPausedRef.current = paused;
  }, []);

  useEffect(() => {
    let active = true;
    const source = new EventSource("/api/scan/events");

    source.onopen = () => {
      if (active) {
        setConnected(true);
        setError(null);
      }
    };
    source.onmessage = (event) => {
      if (!active) {
        return;
      }
      try {
        const data: unknown = JSON.parse(event.data);
        const status = parseScanStatus(data);
        setConnected(true);
        setScanState((previous) =>
          sameScanStatus(previous, status) ? previous : status,
        );
        setError(status.watch_error ?? status.error);
        if (
          status.status === "completed" &&
          status.committed_at !== null &&
          status.committed_at !== lastHandledCommitRef.current
        ) {
          lastHandledCommitRef.current = status.committed_at;
          if (detailIdRef.current === null && !commitPausedRef.current) {
            onCommitRef.current();
          }
        }
      } catch (error: unknown) {
        if (active) {
          setError(errorMessage(error));
        }
      }
    };
    source.onerror = () => {
      if (active) {
        setConnected(false);
        setError("Scan event stream disconnected; reconnecting…");
      }
    };

    return () => {
      active = false;
      source.close();
    };
  }, []);

  useEffect(() => {
    const update: ScanStatusUpdate = {
      scanning,
      scanStatus: scanStatusLabel(scanState),
      error,
    };
    const previous = lastUpdateRef.current;
    if (
      previous?.scanning === update.scanning &&
      previous.scanStatus === update.scanStatus &&
      previous.error === update.error
    ) {
      return;
    }
    lastUpdateRef.current = update;
    onStatusChangeRef.current?.(update);
  }, [scanState, scanning, error]);

  return { scanState, scanning, error, markCommitHandled, setCommitPaused };
}

import {
  isFiniteNumber,
  isNullableNumber,
  isNullableString,
  isRecord,
  requestResponse,
  requestValidated,
} from "./api";

/** What a finished scan published. */
export interface RescanResult {
  count: number;
  committed_at: number;
  snapshot: number;
}

export interface ScanStatus {
  scan_id: number;
  status: "idle" | "queued" | "scanning" | "completed" | "failed";
  last_trigger: string | null;
  error: string | null;
  /** When a scan last published a snapshot, and the number of artworks in it. */
  committed_at: number | null;
  count: number;
  /** The works whose files are gone, which are kept for when they return. */
  missing: number;
  /** The catalog snapshot, which saved edits change too. Null before the first. */
  snapshot: number | null;
  /** How many artworks the running scan has read. */
  scanned: number;
  /** Why nobody watches the art root for changes. */
  watch_error: string | null;
  /** The catalog may have missed changes for a while. */
  stale: boolean;
}

const SCAN_STATUSES = ["idle", "queued", "scanning", "completed", "failed"] as const;

function isScanStatus(value: unknown): value is ScanStatus {
  if (!isRecord(value)) {
    return false;
  }
  return (
    isFiniteNumber(value.scan_id) &&
    SCAN_STATUSES.some((status) => status === value.status) &&
    isNullableString(value.last_trigger) &&
    isNullableString(value.error) &&
    isNullableNumber(value.committed_at) &&
    isFiniteNumber(value.count) &&
    isFiniteNumber(value.missing) &&
    isNullableNumber(value.snapshot) &&
    isFiniteNumber(value.scanned) &&
    isNullableString(value.watch_error) &&
    typeof value.stale === "boolean"
  );
}

function isRescanResult(value: unknown): value is RescanResult {
  return (
    isRecord(value) &&
    isFiniteNumber(value.count) &&
    isFiniteNumber(value.committed_at) &&
    isFiniteNumber(value.snapshot)
  );
}

export function requestRescan(): Promise<RescanResult> {
  return requestValidated("/api/rescan", { method: "POST" }, isRescanResult);
}

/** Forget the missing works for good. Fails when another number of them is missing
 * than the user was told. */
export async function removeMissingWorks(told: number): Promise<void> {
  await requestResponse(`/api/scan/missing?count=${told}`, { method: "DELETE" });
}

export function parseScanStatus(value: unknown): ScanStatus {
  if (!isScanStatus(value)) {
    throw new Error("Invalid scan status");
  }
  return value;
}

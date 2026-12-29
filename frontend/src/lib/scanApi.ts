import { requestResponse, requestValidated } from "./api";
import {
  isFiniteNumber,
  isNullableNumber,
  isNullableString,
  isRecord,
} from "./guards";
import { isTold, type Told } from "./told";

/** What was in the art root before, and is kept for when it returns. */
export interface Missing {
  /** Works without any file left. */
  works: number;
  /** Files that are gone of works that have another identical one. */
  copies: number;
}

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
  /** Why it failed. */
  error: Told | null;
  /** When a scan last published a snapshot, and the number of artworks in it. */
  committed_at: number | null;
  count: number;
  /** How many works and how many copies are missing. */
  missing: number;
  missing_copies: number;
  /** The catalog snapshot, which saved edits change too. Null before the first. */
  snapshot: number | null;
  /** How many artworks the running scan has read. */
  scanned: number;
  /** Why nobody watches the art root for changes. */
  watch_error: string | null;
  /** The catalog may have missed changes for a while. */
  stale: boolean;
  /** The art root changes, and a scan follows once that pauses, or goes on. */
  changing: boolean;
  /** The language that names and texts are in. */
  language: string;
}

const SCAN_STATUSES = ["idle", "queued", "scanning", "completed", "failed"] as const;

type ToldStatus = Omit<ScanStatus, "error"> & { error?: unknown };

function isToldStatus(value: unknown): value is ToldStatus {
  if (!isRecord(value)) {
    return false;
  }
  return (
    isFiniteNumber(value.scan_id) &&
    SCAN_STATUSES.some((status) => status === value.status) &&
    isNullableString(value.last_trigger) &&
    isNullableNumber(value.committed_at) &&
    isFiniteNumber(value.count) &&
    isFiniteNumber(value.missing) &&
    isFiniteNumber(value.missing_copies) &&
    isNullableNumber(value.snapshot) &&
    isFiniteNumber(value.scanned) &&
    isNullableString(value.watch_error) &&
    typeof value.stale === "boolean" &&
    typeof value.changing === "boolean" &&
    typeof value.language === "string"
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

/** Forget the missing works and the missing copies for good. Removes nothing and
 * fails when either number is not what the user was told. */
export async function removeMissing({ works, copies }: Missing): Promise<void> {
  await requestResponse(`/api/scan/missing?works=${works}&copies=${copies}`, {
    method: "DELETE",
  });
}

/** An open page can meet a code of a newer server. */
const toldReason = (error: unknown): Told =>
  isTold(error) ? error : { code: "scan-failed", values: {} };

export function parseScanStatus(value: unknown): ScanStatus {
  if (!isToldStatus(value)) {
    throw new Error("Invalid scan status");
  }
  const { error = null } = value;
  return { ...value, error: error === null ? null : toldReason(error) };
}

export interface Artwork {
  id: string;
  sha256: string;
  relative_path: string;
  filename: string;
  folder: string;
  title: string;
  artist: string | null;
  year: number | null;
  tags?: string[] | null;
  collections?: string[] | null;
  favorite: boolean;
  width: number | null;
  height: number | null;
  orientation: number | null;
  format: string | null;
  file_size: number;
  modified_at: number;
  thumbnail_url: string;
  original_url: string;
}

export interface CollectionOption {
  source: string;
  name: string;
}

export interface ArtworkPage {
  items: Artwork[];
  total: number;
  limit: number;
  offset: number;
  next_offset: number | null;
  next_cursor?: string | null;
  has_more: boolean;
  folders: string[];
  collections: CollectionOption[];
  error?: string;
}

export interface RescanPage extends ArtworkPage {
  status: string;
  count: number;
  scanned: number;
  committed_at: number;
}

export interface ScanStatus {
  scan_id: number;
  status: "idle" | "queued" | "scanning" | "completed" | "failed";
  last_trigger: string | null;
  error: string | null;
  committed_at: number | null;
  count: number;
  scanned: number;
  watch_error: string | null;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}

function isFiniteNumber(value: unknown): value is number {
  return typeof value === "number" && Number.isFinite(value);
}

function isNullableNumber(value: unknown): value is number | null {
  return value === null || isFiniteNumber(value);
}

function isOptionalStringArray(value: unknown): boolean {
  return (
    value === undefined ||
    value === null ||
    (Array.isArray(value) &&
      value.every((item: unknown) => typeof item === "string"))
  );
}

const STRING_FIELDS = [
  "id",
  "sha256",
  "relative_path",
  "filename",
  "folder",
  "title",
  "thumbnail_url",
  "original_url",
] as const;
const NULLABLE_STRING_FIELDS = ["artist", "format"] as const;
const NULLABLE_NUMBER_FIELDS = [
  "year",
  "width",
  "height",
  "orientation",
] as const;
const NUMBER_FIELDS = ["file_size", "modified_at"] as const;

function isArtwork(value: unknown): value is Artwork {
  if (!isRecord(value)) {
    return false;
  }

  return (
    STRING_FIELDS.every((field) => typeof value[field] === "string") &&
    NULLABLE_STRING_FIELDS.every(
      (field) => value[field] === null || typeof value[field] === "string",
    ) &&
    NULLABLE_NUMBER_FIELDS.every((field) => isNullableNumber(value[field])) &&
    NUMBER_FIELDS.every((field) => isFiniteNumber(value[field])) &&
    typeof value.favorite === "boolean" &&
    isOptionalStringArray(value.tags) &&
    isOptionalStringArray(value.collections)
  );
}

function isCollectionOption(value: unknown): value is CollectionOption {
  return (
    isRecord(value) &&
    typeof value.source === "string" &&
    typeof value.name === "string"
  );
}

function isArtworkPage(value: unknown): value is ArtworkPage {
  if (!isRecord(value) || !Array.isArray(value.items)) {
    return false;
  }

  return (
    value.items.every((item: unknown) => isArtwork(item)) &&
    isFiniteNumber(value.total) &&
    isFiniteNumber(value.limit) &&
    isFiniteNumber(value.offset) &&
    (value.next_offset === null || isFiniteNumber(value.next_offset)) &&
    (value.next_cursor === undefined ||
      value.next_cursor === null ||
      (typeof value.next_cursor === "string" && value.next_cursor.length > 0)) &&
    typeof value.has_more === "boolean" &&
    Array.isArray(value.folders) &&
    value.folders.every((folder: unknown) => typeof folder === "string") &&
    Array.isArray(value.collections) &&
    value.collections.every(isCollectionOption) &&
    (value.error === undefined || typeof value.error === "string")
  );
}

const SCAN_STATUSES = ["idle", "queued", "scanning", "completed", "failed"] as const;

function isNullableString(value: unknown): boolean {
  return value === null || typeof value === "string";
}

function isScanStatus(value: unknown): value is ScanStatus {
  if (!isRecord(value)) {
    return false;
  }
  return (
    isFiniteNumber(value.scan_id) &&
    SCAN_STATUSES.some((status) => status === value.status) &&
    isNullableString(value.last_trigger) &&
    isNullableString(value.error) &&
    (value.committed_at === null || isFiniteNumber(value.committed_at)) &&
    isFiniteNumber(value.count) &&
    isFiniteNumber(value.scanned) &&
    isNullableString(value.watch_error)
  );
}

function isRescanPage(value: unknown): value is RescanPage {
  if (!isArtworkPage(value) || !isRecord(value)) {
    return false;
  }

  return (
    typeof value.status === "string" &&
    isFiniteNumber(value.count) &&
    isFiniteNumber(value.scanned) &&
    isFiniteNumber(value.committed_at)
  );
}

async function fetchJson(url: string, options?: RequestInit): Promise<unknown> {
  const response = await fetch(url, options);
  if (!response.ok) {
    throw new Error(`Request failed (${response.status})`);
  }
  return (await response.json()) as unknown;
}

async function requestValidated<T>(
  url: string,
  options: RequestInit | undefined,
  guard: (value: unknown) => value is T,
): Promise<T> {
  const payload = await fetchJson(url, options);
  if (!guard(payload)) {
    throw new Error("Invalid API response");
  }
  return payload;
}

export function requestArtwork(
  url: string,
  options?: RequestInit,
): Promise<Artwork> {
  return requestValidated(url, options, isArtwork);
}

export function requestArtworkPage(
  url: string,
  options?: RequestInit,
): Promise<ArtworkPage> {
  return requestValidated(url, options, isArtworkPage);
}

export function requestRescanPage(
  url: string,
  options?: RequestInit,
): Promise<RescanPage> {
  return requestValidated(url, options, isRescanPage);
}

export function parseScanStatus(value: unknown): ScanStatus {
  if (!isScanStatus(value)) {
    throw new Error("Invalid scan status");
  }
  return value;
}

export function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : String(error);
}

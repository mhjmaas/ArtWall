/** Reading the artist, title, and year from the names of files. */

import { requestValidated } from "@/lib/api";
import { isCount, isNullableString, isRecord } from "@/lib/guards";

const ADDRESS = "/api/file-names";

export interface FileNames {
  /** They are read, now and for art that is added later. */
  read: boolean;
  pictures: number;
  /** The pictures that are named with an artist and a title. */
  named: number;
  /** One of those names. */
  example: string | null;
}

function isFileNames(value: unknown): value is FileNames {
  return (
    isRecord(value) &&
    typeof value.read === "boolean" &&
    isCount(value.pictures) &&
    isCount(value.named) &&
    isNullableString(value.example)
  );
}

export function requestFileNames(signal: AbortSignal): Promise<FileNames> {
  return requestValidated(ADDRESS, { signal }, isFileNames);
}

/** Settled once the art that is there already has its details, too. */
export function switchFileNames(read: boolean): Promise<FileNames> {
  return requestValidated(
    ADDRESS,
    {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ read }),
    },
    isFileNames,
  );
}

/** Having the Curator curate one artwork now, and following how it goes. */

import { isRecord, isStringArray, requestValidated } from "@/lib/api";

const WORK = "/api/curator/curating";
export const CURATING_EVENTS = `${WORK}/events`;

const RESULTS = ["curated", "unable-to-match", "failed"] as const;

/** How a task on a work ended. */
export interface Ended {
  result: (typeof RESULTS)[number];
  /** In plain words, such as "Unable to match. The notes say why." */
  message: string;
}

/** How the Curator does with one work. */
export interface WorkStatus {
  running: boolean;
  /** Its latest steps, the last one last. */
  steps: string[];
  ended: Ended | null;
}

function isEnded(value: unknown): value is Ended {
  return (
    isRecord(value) &&
    RESULTS.some((result) => result === value.result) &&
    typeof value.message === "string"
  );
}

function isWorkStatus(value: unknown): value is WorkStatus {
  return (
    isRecord(value) &&
    typeof value.running === "boolean" &&
    isStringArray(value.steps) &&
    (value.ended === null || isEnded(value.ended))
  );
}

/** Read how the Curator does with each work, by Artwork ID. */
export function curatingStatuses(
  value: unknown,
): Record<string, WorkStatus> | null {
  if (!isRecord(value) || !isRecord(value.works)) {
    return null;
  }
  const statuses: Record<string, WorkStatus> = {};
  for (const [artworkId, status] of Object.entries(value.works)) {
    if (!isWorkStatus(status)) {
      return null;
    }
    statuses[artworkId] = status;
  }
  return statuses;
}

/** Start curating a work of art now. */
export function startCurating(artworkId: string): Promise<WorkStatus> {
  return requestValidated(
    WORK,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ id: artworkId }),
    },
    isWorkStatus,
  );
}

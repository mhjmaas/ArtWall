/** Having the Curator curate one artwork again, first in its queue, and following
how it goes. */

import { requestValidated } from "@/lib/api";
import { isRecord } from "@/lib/guards";
import { isTold, type Told } from "@/lib/told";
import { requestArtwork, type CompleteArtwork } from "@/lib/completeArtwork";
import { toAddress } from "@/lib/navigation/addressText";

const WORK = "/api/curator/curating";
export const CURATING_EVENTS = `${WORK}/events`;

const RESULTS = ["curated", "unable-to-match", "failed"] as const;

/** How a task on a work ended. */
export interface Ended {
  result: (typeof RESULTS)[number];
  message: Told;
}

/** How the Curator does with one work. */
export interface WorkStatus {
  running: boolean;
  /** It waits in the queue, because a user asked to curate it again. */
  waiting: boolean;
  /** Its latest steps, the last one last. */
  steps: Told[];
  ended: Ended | null;
}

function isEnded(value: unknown): value is Ended {
  return (
    isRecord(value) &&
    RESULTS.some((result) => result === value.result) &&
    isTold(value.message)
  );
}

function isWorkStatus(value: unknown): value is WorkStatus {
  return (
    isRecord(value) &&
    typeof value.running === "boolean" &&
    typeof value.waiting === "boolean" &&
    Array.isArray(value.steps) &&
    value.steps.every(isTold) &&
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

/** Curate a work of art again, first in the queue. */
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

/** Have the Curator translate what a work lacks in a language, first in its queue. */
export async function askForTranslation(
  artworkId: string,
  language: string,
): Promise<void> {
  await requestValidated(
    "/api/translations/work",
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ id: artworkId, language }),
    },
    (value): value is { waits: boolean } =>
      isRecord(value) && typeof value.waits === "boolean",
  );
}

/** Load everything about a work, as the Curator left it. */
export function requestWork(
  artworkId: string,
  signal?: AbortSignal,
): Promise<CompleteArtwork> {
  return requestArtwork(`/api/art/${toAddress(artworkId)}`, { signal });
}

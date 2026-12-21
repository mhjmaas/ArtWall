/** What the Curator's page, the ledge, and the menu say about the queue. */

import { clockTime } from "@/lib/told";
import type { BusyWork, QueueState, QueueStatus } from "./queueApi";

export const count = (number: number) => number.toLocaleString("en-US");

export const works = (number: number) =>
  `${count(number)} ${number === 1 ? "work" : "works"}`;

/** How far it is, in whole percents, as the ledge says it. */
export function percentDone({ done, of }: QueueStatus): number {
  return of ? Math.floor((done / of) * 100) : 0;
}

function roughly(seconds: number): string {
  const minutes = seconds / 60;
  const hours = minutes / 60;
  const days = hours / 24;
  if (days >= 1.5) {
    return `${Math.round(days)} days`;
  }
  if (hours >= 1.5) {
    return `${Math.round(hours)} hours`;
  }
  if (minutes >= 1.5) {
    return `${Math.round(minutes)} minutes`;
  }
  return "a minute";
}

/** The time left, by the latest works, such as "About 4 days left, at 6
 * seconds a work". */
export function timeLeft(status: QueueStatus): string {
  const { seconds_left: left, seconds_a_work: pace } = status;
  if (left === null || pace === null) {
    return "It works out how long this takes from the first works.";
  }
  const each = Math.max(1, Math.round(pace));
  const at = `at ${each} ${each === 1 ? "second" : "seconds"} a work`;
  return left < 60
    ? `Less than a minute left, ${at}`
    : `About ${roughly(left)} left, ${at}`;
}

/** Above a work that the Curator is busy with, and for how long when that is
 * minutes. */
export function lookingAt({ minutes }: BusyWork): string {
  if (minutes < 1) {
    return "Now looking at";
  }
  return `Now looking at, for ${minutes === 1 ? "a minute" : `${count(minutes)} minutes`}`;
}

const HEADINGS: Record<QueueState, string> = {
  "no-model": "The Curator has no model yet",
  "not-started": "The Curator has not started yet",
  working: "The Curator is working",
  pausing: "The Curator is pausing",
  paused: "The Curator is paused",
  lost: "The model does not answer",
  done: "Everything is curated",
};

export function heading(state: QueueState): string {
  return HEADINGS[state];
}

/** What the heading of the page says more. */
export function headingText(status: QueueStatus): string {
  switch (status.state) {
    case "working":
      return timeLeft(status);
    case "pausing":
      return "It finishes the works it is busy with, then stops.";
    case "paused":
      return "It goes on where it stopped.";
    case "lost":
      return "Artwall tries again every minute. The queue is safe, and nothing is skipped.";
    case "done":
      return "New art joins the queue by itself.";
    case "not-started":
      return `It works through ${works(status.more)} of art in the background, folder by folder.`;
    default:
      return "";
  }
}

/** How many works wait for WikiArt and until when; null while none does. */
export function wikiArtWait(
  status: QueueStatus,
): { who: string; why: string } | null {
  const { wikiart, state, counts } = status;
  if (!wikiart || !["working", "pausing", "paused"].includes(state)) {
    return null;
  }
  const time = clockTime(wikiart.again_at);
  const others = state === "working" && counts.waiting > wikiart.works;
  return {
    who: `${works(wikiart.works)} ${wikiart.works === 1 ? "waits" : "wait"} for WikiArt.`,
    why: `It answers ${count(wikiart.per_hour)} times an hour, and goes on at ${time}.${others ? " The Curator does other works meanwhile." : ""}`,
  };
}

/** The line about the Curator in the menu; null where the model says it. */
export function menuLine(status: QueueStatus): string | null {
  const far = `${count(status.done)} of ${works(status.of)}`;
  switch (status.state) {
    case "working":
    case "pausing":
      return `Working: ${far}`;
    case "paused":
      return `Paused: ${far}`;
    case "lost":
      return `The model does not answer: ${far}`;
    case "done":
      return `All ${works(status.of)} of art looked at, ${count(status.counts["unable-to-match"])} without a match`;
    default:
      return null;
  }
}

/** What the ledge of the wall says, on wide screens; null when it says nothing. */
export function chipText(status: QueueStatus): string | null {
  switch (status.state) {
    case "working":
    case "pausing":
      return `Curating, ${percentDone(status)}%`;
    case "paused":
      return "Curator paused";
    case "lost":
      return "Curator stopped";
    default:
      return null;
  }
}

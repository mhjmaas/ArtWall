/** What the Curator's page, the ledge, and the menu say about the queue. */

import { clockTime } from "@/lib/dates";
import type { BusyWork, QueueState, QueueStatus } from "./queueApi";

export const count = (number: number) => number.toLocaleString("en-GB");

export const works = (number: number) =>
  `${count(number)} ${number === 1 ? "work" : "works"}`;

/** Names curating the works that a search and filters choose. */
export const curateThese = (number: number) =>
  number === 1 ? "Curate this work" : `Curate these ${works(number)}`;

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

/** The time left in the middle of a sentence, such as "about 4 days left". */
const remaining = (seconds: number) =>
  seconds < 60 ? "less than a minute left" : `about ${roughly(seconds)} left`;

/** The time left, by the latest works, such as "About 4 days left, at 6
 * seconds a work". */
export function timeLeft(status: QueueStatus): string {
  const { seconds_left: left, seconds_a_work: pace } = status;
  if (left === null || pace === null) {
    return "It works out how long this takes from the first works.";
  }
  const each = Math.max(1, Math.round(pace));
  const at = `at ${each} ${each === 1 ? "second" : "seconds"} a work`;
  const words = remaining(left);
  return `${words.charAt(0).toUpperCase()}${words.slice(1)}, ${at}`;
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
    why: `It answers ${count(wikiart.per_hour)} times an hour, and Artwall tries again at ${time}.${others ? " The Curator does other works meanwhile." : ""}`,
  };
}

/** How far it is, in percents with one decimal, as wide as a bar shows it. */
export function shareDone({ done, of }: QueueStatus): number {
  return of ? Math.round((done / of) * 1000) / 10 : 0;
}

export const NO_MODEL = "No model connected yet";

/** The line under the Curator's name in the menu, with the name of its model. */
export function menuLine(status: QueueStatus, model: string): string {
  switch (status.state) {
    case "no-model":
      return NO_MODEL;
    case "not-started":
      return "Not started yet";
    case "working":
      return status.seconds_left === null
        ? "Working"
        : `Working, ${remaining(status.seconds_left)}`;
    case "pausing":
      return "Pausing, after the works it is busy with";
    case "paused":
      return "Paused";
    case "lost":
      return heading("lost");
    case "done":
      return `Up to date, with ${model}`;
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

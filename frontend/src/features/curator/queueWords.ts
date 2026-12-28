/** What the Curator’s page, the ledge, and the menu say about the state of the queue,
 * from the messages, and how far it is. */

import type { QueueStatus } from "./queueApi";
import type { QueueWords } from "./language/queue/messages";

/** How far it is, in whole percents, as the ledge says it. */
export function percentDone({ done, of }: QueueStatus): number {
  return of ? Math.floor((done / of) * 100) : 0;
}

/** How far it is, in percents with one decimal, as wide as a bar shows it. */
export function shareDone({ done, of }: QueueStatus): number {
  return of ? Math.round((done / of) * 1000) / 10 : 0;
}

/** The time left, by the latest works, such as "About 4 days left, at 6
 * seconds a work". */
export function timeLeft(status: QueueStatus, { more }: QueueWords): string {
  const { seconds_left: left, seconds_a_work: pace } = status;
  return left === null || pace === null
    ? more.workingOut
    : more.working(left, Math.max(1, Math.round(pace)));
}

/** What the heading of the page says more. */
export function headingText(status: QueueStatus, words: QueueWords): string {
  switch (status.state) {
    case "working":
      return timeLeft(status, words);
    case "not-started":
      return words.more.notStarted(status.more);
    case "no-model":
      return "";
    default:
      return words.more[status.state];
  }
}

/** How many works wait for WikiArt and until when; null while none does. */
export function wikiArtWait(
  status: QueueStatus,
  { progress }: QueueWords,
): { who: string; why: string } | null {
  const { wikiart, state, counts } = status;
  if (!wikiart || !["working", "pausing", "paused"].includes(state)) {
    return null;
  }
  const others = state === "working" && counts.waiting > wikiart.works;
  return {
    who: progress.wikiArt.who(wikiart.works),
    why: progress.wikiArt.why(wikiart.per_hour, wikiart.again_at, others),
  };
}

/** The line under the Curator's name in the menu, with the name of its model. */
export function menuLine(
  status: QueueStatus,
  model: string,
  { menu, headings }: QueueWords,
): string {
  switch (status.state) {
    case "no-model":
      return menu.noModel;
    case "not-started":
      return menu.notStarted;
    case "working":
      return menu.working(status.seconds_left);
    case "pausing":
      return menu.pausing;
    case "paused":
      return menu.paused;
    case "lost":
      return headings.lost;
    case "done":
      return menu.done(model);
  }
}

/** What the ledge of the wall says, on wide screens; null when it says nothing. */
export function chipText(
  status: QueueStatus,
  { chip }: QueueWords,
): string | null {
  switch (status.state) {
    case "working":
    case "pausing":
      return chip.curating(percentDone(status));
    case "paused":
      return chip.paused;
    case "lost":
      return chip.stopped;
    default:
      return null;
  }
}

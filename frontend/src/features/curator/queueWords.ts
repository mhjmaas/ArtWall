/** What the Curator’s page, the ledge, and the menu say about the state of the queue,
 * from the messages, and how far it is. */

import type { QueueState, QueueStatus } from "./queueApi";
import type {
  Translated,
  TranslatingNow,
} from "@/features/curator/translating/translatingApi";
import type { QueueWords } from "./language/queue/messages";

/** What the page tells of translating first, or null when that is curating. */
export const translatingFirst = ({ leads, translating }: QueueStatus) =>
  leads === "translating" ? translating : null;

/** What is counted of the queue. */
export interface Counted {
  done: number;
  of: number;
  /** They are names of artists and lists, in an order without works. */
  areNames: boolean;
}

/** Count what the page tells of first. Null when that is one work or a few that a user
 * asked to translate, or an order that is done. */
export function countedOf(status: QueueStatus): Counted | null {
  if (status.leads === "curating") {
    return { done: status.done, of: status.of, areNames: false };
  }
  const now = status.translating;
  if (now?.works) {
    return { done: now.done, of: now.works, areNames: false };
  }
  return now?.names
    ? { done: now.names_done, of: now.names, areNames: true }
    : null;
}

/** How far it is, in whole percents, as the ledge says it. */
export function percentDone({ done, of }: Counted): number {
  return of ? Math.floor((done / of) * 100) : 0;
}

/** How far it is, in percents with one decimal, as wide as a bar shows it. */
export function shareDone({ done, of }: Counted): number {
  return of ? Math.round((done / of) * 1000) / 10 : 0;
}

/** Tell whether an order was done without translating anything. */
export const isNothing = ({ works, names }: Translated) =>
  works === 0 && names === 0;

/** The heading of the page. */
export function heading(status: QueueStatus, words: QueueWords): string {
  const { translating, headings } = words;
  if (status.leads === "translating") {
    if (status.translated) {
      return isNothing(status.translated)
        ? translating.nothing
        : translating.done;
    }
    if (status.state === "working") {
      return translating.working;
    }
  }
  return headings[status.state];
}

/** The time left, by the latest works, such as "About 4 days left, at 6
 * seconds a work". */
export function timeLeft(status: QueueStatus, { more }: QueueWords): string {
  const { seconds_left: left, seconds_a_work: pace } = status;
  return left === null || pace === null
    ? more.workingOut
    : more.working(left, Math.max(1, Math.round(pace)));
}

function translatingText(
  state: QueueState,
  now: TranslatingNow,
  { more, translating }: QueueWords,
): string {
  switch (state) {
    case "pausing":
      return translating.more.pausing(now.language);
    case "paused":
      return translating.more.paused(now.language);
    case "lost":
      return translating.more.lost(now.language, more.lost);
    default:
      return now.is_order || now.to_do
        ? translating.more.now(now)
        : translating.more.finishing(now.language);
  }
}

/** What the heading of the page says more. */
export function headingText(status: QueueStatus, words: QueueWords): string {
  const now = translatingFirst(status);
  if (now) {
    return translatingText(status.state, now, words);
  }
  if (status.leads === "translating" && status.translated) {
    const { language, seconds } = status.translated;
    const { done, nothing } = words.translating.more;
    return isNothing(status.translated)
      ? nothing(language)
      : done(language, seconds);
  }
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
  { menu, headings, translating }: QueueWords,
): string {
  const now = translatingFirst(status);
  if (now && status.state === "working") {
    return translating.menu(now.seconds_left);
  }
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
  { chip, translating }: QueueWords,
): string | null {
  switch (status.state) {
    case "working":
    case "pausing": {
      const counted = countedOf(status);
      const percent = counted && percentDone(counted);
      return status.leads === "translating"
        ? translating.chip(percent)
        : chip.curating(percent ?? 0);
    }
    case "paused":
      return chip.paused;
    case "lost":
      return chip.stopped;
    default:
      return null;
  }
}

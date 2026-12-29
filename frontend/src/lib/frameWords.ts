/** What a Frame does, in a few words beside its name, and why it did not do something. */

import type { Frame } from "./framesApi";
import { wordsWithTitle, type ToldCode } from "./language/codes/list";
import type { SharedMessages } from "./language/messages";
import { reasonOf, refusedFields, toldBy } from "./requestErrors";
import { inPlainWords } from "./told";

/** What it shows, or why that is not known. */
export function frameNote(
  { shows, state, works }: Frame,
  { frame }: SharedMessages,
): string {
  if (shows) {
    return frame.shows(shows.title);
  }
  if (state === "connected") {
    return works ? frame.showsOther : frame.showsNothing;
  }
  return frame.state[state];
}

/** The Frames that show an artwork, as in "the Living Room Frame". */
export function framesShowing(
  frames: Frame[],
  artworkId: string,
  words: SharedMessages,
): string | null {
  const names = frames
    .filter(({ shows }) => shows?.id === artworkId)
    .map(({ name }) => name);
  return names.length > 0 ? words.frames(names) : null;
}

/** Why a Frame did not do what was asked. */
export interface FrameProblem {
  title: string;
  advice: string;
}

/** The address that was entered is refused, for whatever is wrong with it. */
const NO_ADDRESS = "tv-address-not-accepted";

/** Tells what can be done about it. Null when it is not about the Frame. */
export const frameProblemCode = (error: Error): ToldCode["code"] | null =>
  refusedFields(error).address ? NO_ADDRESS : (toldBy(error)?.code ?? null);

export function frameProblem(
  error: Error,
  words: SharedMessages,
): FrameProblem {
  const { address } = refusedFields(error);
  const told = address
    ? ({ code: NO_ADDRESS, values: {} } as const)
    : toldBy(error);
  const { title, advice } = (told && wordsWithTitle(told, words.codes)) ?? {
    title: words.frame.failed,
    advice: reasonOf(error, words),
  };
  // An address can also have something in it that no text may have.
  const isOther =
    address && typeof address !== "string" && address.code !== NO_ADDRESS;
  return { title, advice: isOther ? inPlainWords(address, words) : advice };
}

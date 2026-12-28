/** What a Frame does, in a few words beside its name, and why it did not do something. */

import type { Frame } from "./framesApi";
import { wordsWithTitle } from "./language/codes/list";
import type { SharedMessages } from "./language/messages";
import { reasonOf, refusedFields, toldBy } from "./requestErrors";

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

/** What the server told about it, which can be about the address that was entered. */
function toldOf(error: Error) {
  const { address } = refusedFields(error);
  return address && typeof address !== "string" ? address : toldBy(error);
}

/** Tells what can be done about it. Null when it is not about the Frame. */
export const frameProblemCode = (error: Error) => toldOf(error)?.code ?? null;

export function frameProblem(
  error: Error,
  words: SharedMessages,
): FrameProblem {
  const told = toldOf(error);
  return (
    (told && wordsWithTitle(told, words.codes)) ?? {
      title: words.frame.failed,
      advice: reasonOf(error, words),
    }
  );
}

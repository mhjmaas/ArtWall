/** What a Frame does, in a few words beside its name. */

import type { Frame } from "./framesApi";
import type { SharedMessages } from "./language/messages";

/** Whether it is there. */
export function frameState({ state }: Frame): string {
  switch (state) {
    case "unknown":
      return "Looking for it…";
    case "connected":
      return "Connected";
    case "asleep":
      return "Asleep";
    case "silent":
      return "Does not answer";
    case "forgotten":
      return "No longer lets Artwall in";
  }
}

/** What it shows, or why that is not known. */
export function frameNote(frame: Frame): string {
  if (frame.shows) {
    return `Shows ${frame.shows.title}`;
  }
  if (frame.state === "connected") {
    return frame.works ? "Shows something else" : "Nothing of yours yet";
  }
  return frameState(frame);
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

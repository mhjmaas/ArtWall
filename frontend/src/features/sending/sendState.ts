/** Sending one artwork, from choosing its mat to what came of it. */

import type { ScreenView } from "@/components/FramedPicture";
import type { Frame } from "@/lib/framesApi";
import type { ToldCode } from "@/lib/language/codes/list";

/** The IDs of what the user picked. */
export interface PickedMat {
  /** Null for "None". */
  type: string | null;
  color: string | null;
}

export interface SendState {
  artworkId: string;
  /** The panel waits for its mats first, and then for the move that opens it. */
  panel: "closed" | "waiting" | "opening" | "open";
  /** Null until the user picks something. Until then, the mat is the server's start. */
  picked: PickedMat | null;
  /** The send that is under way. It keeps its Frame when another one is chosen. */
  attempt: { number: number; frame: Frame } | null;
  /** Why the last send did not work, and where to. */
  failure: { error: Error; frame: Frame } | null;
  /** What came of the last send. */
  sent: ToldCode | null;
  /** What was sent with a mat stays on view, until something else happens. */
  sentScreen: ScreenView | null;
}

export function untouched(artworkId: string): SendState {
  return {
    artworkId,
    panel: "closed",
    picked: null,
    attempt: null,
    failure: null,
    sent: null,
    sentScreen: null,
  };
}

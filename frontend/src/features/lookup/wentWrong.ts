import type { SharedMessages } from "@/lib/language/messages";
import { reasonOf, whyOf } from "@/lib/requestErrors";
import type { Told } from "@/lib/told";

/** What went wrong with a key or an address, as it was told: nobody knows whether it
 * works, or the stored one could not be removed. */
export type WentWrong =
  | { state: "unknown"; reason: Told | Error }
  | { state: "not-removed"; reason: Error };

/** The same in words. */
export function inWordsOf(
  wrong: WentWrong,
  notRemoved: (why: string) => string,
  shared: SharedMessages,
): { state: "unknown"; reason: string } {
  return {
    state: "unknown",
    reason:
      wrong.state === "unknown"
        ? whyOf(wrong.reason, shared)
        : notRemoved(reasonOf(wrong.reason, shared)),
  };
}

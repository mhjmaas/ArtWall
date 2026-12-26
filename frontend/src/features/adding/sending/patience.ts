import { isUnanswered } from "./refusals";

/** About half a minute in all, which is long enough for a restart of Artwall. */
const PAUSES_MS = [1_000, 2_000, 4_000, 8_000, 15_000];

/** Do something again as long as no answer comes, with a longer pause each time. Gives
 * up at the last failure, at a refusal, and once the signal says so. */
export async function patiently<T>(
  work: () => Promise<T>,
  onPause: () => void,
  signal: AbortSignal,
): Promise<T> {
  for (const pause of PAUSES_MS) {
    try {
      return await work();
    } catch (error: unknown) {
      if (signal.aborted || !isUnanswered(error)) {
        throw error;
      }
    }
    onPause();
    await new Promise((resolve) => window.setTimeout(resolve, pause));
    signal.throwIfAborted();
  }
  return work();
}

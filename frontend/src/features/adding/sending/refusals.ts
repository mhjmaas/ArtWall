import { RequestError, toldBy } from "@/lib/requestErrors";

/** What a proxy or Home Assistant answers while Artwall itself does not. */
const NOBODY_BEHIND_IT = [502, 503, 504];

/** What Artwall itself refuses has a code, and what something in between does not. */
export const refusedCode = (error: unknown) => toldBy(error)?.code ?? null;

/** Whether Artwall was not heard, which is not the same as a refusal. */
export function isUnanswered(error: unknown): boolean {
  return (
    !(error instanceof RequestError) ||
    (refusedCode(error) === null && NOBODY_BEHIND_IT.includes(error.status))
  );
}

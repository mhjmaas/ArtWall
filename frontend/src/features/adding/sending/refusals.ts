import { isRecord } from "@/lib/guards";
import { RequestError } from "@/lib/requestErrors";

/** What a proxy or Home Assistant answers while Artwall itself does not. */
const NOBODY_BEHIND_IT = [502, 503, 504];

/** What Artwall itself refuses has a kind, and what something in between does not. */
export function refusedKind(error: unknown): string | null {
  return error instanceof RequestError &&
    isRecord(error.detail) &&
    typeof error.detail.kind === "string"
    ? error.detail.kind
    : null;
}

/** Whether Artwall was not heard, which is not the same as a refusal. */
export function isUnanswered(error: unknown): boolean {
  return (
    !(error instanceof RequestError) ||
    (refusedKind(error) === null && NOBODY_BEHIND_IT.includes(error.status))
  );
}

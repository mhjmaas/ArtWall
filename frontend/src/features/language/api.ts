/** The language that a new Artwall starts in, which the first-time setup asks for. */

import { requestValidated } from "@/lib/api";
import { isNullableString, isRecord } from "@/lib/guards";
import type { FoundLanguage } from "./starting";

const ADDRESS = "/api/language";

export interface ServedLanguage {
  chosen: string;
  /** False as long as Artwall is only in English because nobody chose. */
  is_chosen: boolean;
  /** The language that Artwall started in because Home Assistant was in it. */
  because_of_home_assistant: string | null;
}

const isServedLanguage = (value: unknown): value is ServedLanguage =>
  isRecord(value) &&
  typeof value.chosen === "string" &&
  typeof value.is_chosen === "boolean" &&
  isNullableString(value.because_of_home_assistant);

export function requestLanguage(signal: AbortSignal): Promise<ServedLanguage> {
  return requestValidated(ADDRESS, { signal }, isServedLanguage);
}

/** Start in the language that this page found, unless there is a choice already. */
export function startInLanguage({
  language,
  isOfHomeAssistant,
}: FoundLanguage): Promise<ServedLanguage> {
  return requestValidated(
    `${ADDRESS}/start`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        language,
        because_of_home_assistant: isOfHomeAssistant,
      }),
    },
    isServedLanguage,
  );
}

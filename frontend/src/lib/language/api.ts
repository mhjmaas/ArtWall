/** Choosing the language of Artwall, for everybody who uses it. */

import { requestValidated } from "@/lib/api";
import { isRecord } from "@/lib/guards";
import type { Language } from "./language";

const isAnswer = (value: unknown): value is { chosen: string } =>
  isRecord(value) && typeof value.chosen === "string";

/** Settled once every name and text shows in it. */
export async function chooseLanguage(language: Language): Promise<void> {
  await requestValidated(
    "/api/language",
    {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ language }),
    },
    isAnswer,
  );
}

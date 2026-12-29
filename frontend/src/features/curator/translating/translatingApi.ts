/** What the Curator's queue tells of translating, and trying again what did not work. */

import { requestValidated } from "@/lib/api";
import { isFiniteNumber, isNullableNumber, isRecord } from "@/lib/guards";

const STEPS = ["sources", "names", "works"] as const;

/** What waits for a translation now. */
export interface TranslatingNow {
  /** That of the order, which can be another one than that of the page. */
  language: string;
  /** Titles and artists come from the sources first, then the names of artists and lists
   * are translated, and then the works. */
  step: (typeof STEPS)[number];
  /** Without an order, only works wait for which a user asked on their pages, or that got
   * another match. When none does, all of it was stopped, and it finishes what it was
   * at. */
  is_order: boolean;
  /** The works of the order, and those that wait for nothing more, also because they
   * failed. */
  works: number;
  done: number;
  to_do: number;
  /** Of the works of the order, those that failed, and those for which a source did not
   * answer about their title. */
  failed: number;
  without_title: number;
  /** The artists, styles, tags, collections, and suggestions of it. */
  names: number;
  names_done: number;
  seconds_left: number | null;
  /** The languages of the orders that go on after it. */
  after_that: string[];
}

/** An order that is done, as long as that is what the Curator did last. */
export interface Translated {
  language: string;
  works: number;
  names: number;
  seconds: number | null;
}

/** What did not work in a language, until it is ordered again. */
export interface Untranslated {
  language: string;
  works: number;
  names: number;
  /** The works that lack a title or the name of their artist, because a source did not
   * answer, and how many of them lack the title. */
  unanswered: { source: string; works: number; titles: number }[];
}

export const isTranslatingNow = (value: unknown): value is TranslatingNow =>
  isRecord(value) &&
  typeof value.language === "string" &&
  STEPS.some((step) => step === value.step) &&
  typeof value.is_order === "boolean" &&
  isFiniteNumber(value.works) &&
  isFiniteNumber(value.done) &&
  isFiniteNumber(value.to_do) &&
  isFiniteNumber(value.failed) &&
  isFiniteNumber(value.without_title) &&
  isFiniteNumber(value.names) &&
  isFiniteNumber(value.names_done) &&
  isNullableNumber(value.seconds_left) &&
  Array.isArray(value.after_that) &&
  value.after_that.every((one: unknown) => typeof one === "string");

export const isTranslated = (value: unknown): value is Translated =>
  isRecord(value) &&
  typeof value.language === "string" &&
  isFiniteNumber(value.works) &&
  isFiniteNumber(value.names) &&
  isNullableNumber(value.seconds);

export const isUntranslated = (value: unknown): value is Untranslated =>
  isRecord(value) &&
  typeof value.language === "string" &&
  isFiniteNumber(value.works) &&
  isFiniteNumber(value.names) &&
  Array.isArray(value.unanswered) &&
  value.unanswered.every(
    (one: unknown) =>
      isRecord(one) &&
      typeof one.source === "string" &&
      isFiniteNumber(one.works) &&
      isFiniteNumber(one.titles),
  );

/** What to try again: the works or the names that failed, or the works for which a source
 * did not answer. */
export type Retry =
  { what: "failed" | "names" } | { what: "unanswered"; source: string };

/** Have the Curator translate once more what did not work in a language. Return how many
 * works or names that are. */
export async function retryTranslating(
  language: string,
  retry: Retry,
): Promise<number> {
  const answer = await requestValidated(
    "/api/translations/retry",
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ language, ...retry }),
    },
    (value: unknown): value is { ordered: number } =>
      isRecord(value) && isFiniteNumber(value.ordered),
  );
  return answer.ordered;
}

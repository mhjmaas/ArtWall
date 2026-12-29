/** What the works lack in the language of Artwall, and the orders to get that. */

import { requestValidated } from "@/lib/api";
import { isFiniteNumber, isNullableNumber, isRecord } from "@/lib/guards";
import type { Language } from "@/lib/language/language";

const ADDRESS = "/api/translations";
export const TRANSLATIONS_EVENTS = `${ADDRESS}/events`;

export type CuratorWaitsFor = "no-model" | "no-answer" | "paused";
const WAITS_FOR: readonly unknown[] = ["no-model", "no-answer", "paused", null];

/** An order that is not done. It keeps its language after a switch. */
export interface Order {
  language: string;
  works: number;
  done: number;
  /** The Curator translates what the sources do not have. */
  by_curator: boolean;
  /** The artists, styles, tags, collections, and suggestions, which go before the
   * works. */
  names: number;
  names_done: number;
  /** Why the Curator does not go on with it now. */
  curator_waits_for: CuratorWaitsFor | null;
  /** The sources that all works that are left wait for, because they were switched off. */
  waits_for: string[];
}

export interface ByItself {
  works: number;
  /** The languages into which it translates them. */
  languages: string[];
  curator_waits_for: CuratorWaitsFor | null;
}

export interface Translations {
  /** The one that is offered, in which the server shows everything. */
  language: string;
  is_offered: boolean;
  /** Null while an order for this language is not done. */
  works_lacking: number | null;
  /** The styles, tags, collections, and suggestions for those. */
  names_lacking: number | null;
  /** The Curator can translate them. Without a model, only the sources are asked. */
  has_model: boolean;
  /** How long that takes. Null while nobody knows. */
  seconds: number | null;
  /** An order without a model was done, and the Curator has one now. */
  can_do_the_rest: boolean;
  /** Nothing is missing, and the Curator could translate again what it translated. */
  can_translate_again: boolean;
  /** The works that the Curator translates again without an order, because they got
   * another match. Null when none waits. */
  by_itself: ByItself | null;
  /** There is something that no source was asked for yet. */
  can_fetch: boolean;
  /** The works that lack a name because a source did not answer. */
  unanswered: { source: string; works: number }[];
  /** The first one runs, and the others wait for it. */
  orders: Order[];
}

const isOrder = (value: unknown): value is Order =>
  isRecord(value) &&
  typeof value.language === "string" &&
  isFiniteNumber(value.works) &&
  isFiniteNumber(value.done) &&
  typeof value.by_curator === "boolean" &&
  isFiniteNumber(value.names) &&
  isFiniteNumber(value.names_done) &&
  WAITS_FOR.includes(value.curator_waits_for) &&
  Array.isArray(value.waits_for) &&
  value.waits_for.every((one: unknown) => typeof one === "string");

const isByItself = (value: unknown): value is ByItself =>
  isRecord(value) &&
  isFiniteNumber(value.works) &&
  Array.isArray(value.languages) &&
  value.languages.every((one: unknown) => typeof one === "string") &&
  WAITS_FOR.includes(value.curator_waits_for);

export const isTranslations = (value: unknown): value is Translations =>
  isRecord(value) &&
  typeof value.language === "string" &&
  typeof value.is_offered === "boolean" &&
  isNullableNumber(value.works_lacking) &&
  isNullableNumber(value.names_lacking) &&
  typeof value.has_model === "boolean" &&
  isNullableNumber(value.seconds) &&
  typeof value.can_do_the_rest === "boolean" &&
  typeof value.can_translate_again === "boolean" &&
  (value.by_itself === null || isByItself(value.by_itself)) &&
  typeof value.can_fetch === "boolean" &&
  Array.isArray(value.unanswered) &&
  value.unanswered.every(
    (one: unknown) =>
      isRecord(one) &&
      typeof one.source === "string" &&
      isFiniteNumber(one.works),
  ) &&
  Array.isArray(value.orders) &&
  value.orders.every(isOrder);

/** Whether anything waits for a translation, or is translated now, that can be
 * stopped. */
export const isAnyWaiting = ({ orders, by_itself }: Translations): boolean =>
  orders.length > 0 || by_itself !== null;

/** Order all that is lacking in a language: from the sources, and from the Curator when
 * it has a model. Again has it translate once more what it translated before, too. */
export function orderTranslations(
  language: Language,
  again: boolean,
): Promise<Translations> {
  return requestValidated(
    ADDRESS,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ language, again }),
    },
    isTranslations,
  );
}

/** Stop every order, in every language. */
export function stopTranslations(): Promise<Translations> {
  return requestValidated(ADDRESS, { method: "DELETE" }, isTranslations);
}

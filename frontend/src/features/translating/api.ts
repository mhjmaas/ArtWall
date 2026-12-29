/** What the works lack in the language of Artwall, and the orders to get that. */

import { requestValidated } from "@/lib/api";
import { isFiniteNumber, isNullableNumber, isRecord } from "@/lib/guards";
import type { Language } from "@/lib/language/language";

const ADDRESS = "/api/translations";
export const TRANSLATIONS_EVENTS = `${ADDRESS}/events`;

/** An order that is not done. It keeps its language after a switch. */
interface Order {
  language: string;
  works: number;
  done: number;
  /** The sources that all works that are left wait for, because they were switched off. */
  waits_for: string[];
}

export interface Translations {
  /** The one that is offered, in which the server shows everything. */
  language: string;
  is_offered: boolean;
  /** Null while an order for this language is not done. */
  works_lacking: number | null;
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
  Array.isArray(value.waits_for) &&
  value.waits_for.every((one: unknown) => typeof one === "string");

export const isTranslations = (value: unknown): value is Translations =>
  isRecord(value) &&
  typeof value.language === "string" &&
  typeof value.is_offered === "boolean" &&
  isNullableNumber(value.works_lacking) &&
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

/** Fetch the titles and artists that the sources have in a language. */
export function orderTranslations(language: Language): Promise<Translations> {
  return requestValidated(
    ADDRESS,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ language }),
    },
    isTranslations,
  );
}

/** Stop every order, in every language. */
export function stopTranslations(): Promise<Translations> {
  return requestValidated(ADDRESS, { method: "DELETE" }, isTranslations);
}

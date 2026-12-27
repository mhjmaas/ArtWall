/** Web search, which only the Curator uses. The Artwall server keeps the key. */

import { requestValidated } from "@/lib/api";
import { isCount, isNullableNumber, isRecord } from "@/lib/guards";

const ADDRESS = "/api/web-search";
/** Where Tavily shows a user their key, once they signed up. */
export const TAVILY_KEY_PAGE = "https://app.tavily.com/home";

export const ENGINES = [
  { id: "tavily", name: "Tavily" },
  { id: "searxng", name: "Your own SearXNG" },
] as const;
export type Engine = (typeof ENGINES)[number]["id"];

export interface WebSearch {
  enabled: boolean;
  engine: Engine;
  /** The key itself never leaves the server. */
  has_key: boolean;
  /** Tavily refused the stored key since it was stored. */
  key_refused: boolean;
  /** Where the user's SearXNG is, or empty. */
  address: string;
  per_work: number;
  /** Null for no limit. */
  per_month: number | null;
  used_this_month: number;
  /** The day on which the month's count starts again, such as 2027-01-01. */
  starts_again: string;
}

function isWebSearch(value: unknown): value is WebSearch {
  return (
    isRecord(value) &&
    typeof value.enabled === "boolean" &&
    ENGINES.some(({ id }) => id === value.engine) &&
    typeof value.has_key === "boolean" &&
    typeof value.key_refused === "boolean" &&
    typeof value.address === "string" &&
    isCount(value.per_work) &&
    isNullableNumber(value.per_month) &&
    isCount(value.used_this_month) &&
    typeof value.starts_again === "string"
  );
}

/** There is a key or an address that works, as far as is known. */
export const isConnected = (web: WebSearch) =>
  web.engine === "tavily" ? web.has_key && !web.key_refused : web.address !== "";

/** This service is in use, with a key or an address that is stored. */
export const isStored = (web: WebSearch, engine: Engine) =>
  web.engine === engine &&
  (engine === "tavily" ? web.has_key : web.address !== "");

const RESULTS = [
  "accepted",
  "refused",
  "no-json",
  "nothing-there",
  "unknown",
] as const;

export interface ConnectionCheck {
  /** Unknown when the service did not tell, and the message says why. */
  result: (typeof RESULTS)[number];
  message: string;
  /** Web search as it is stored now. */
  web_search: WebSearch;
}

function isCheck(value: unknown): value is ConnectionCheck {
  return (
    isRecord(value) &&
    RESULTS.some((result) => result === value.result) &&
    typeof value.message === "string" &&
    isWebSearch(value.web_search)
  );
}

export interface WebTest {
  message: string;
  web_search: WebSearch;
}

function isTest(value: unknown): value is WebTest {
  return (
    isRecord(value) &&
    typeof value.message === "string" &&
    isWebSearch(value.web_search)
  );
}

const withBody = (method: string, body: unknown): RequestInit => ({
  method,
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body),
});

export function requestWebSearch(signal: AbortSignal): Promise<WebSearch> {
  return requestValidated(ADDRESS, { signal }, isWebSearch);
}

/** Try a key or an address. One that works is stored, and switches it on. */
export function checkConnection(
  engine: Engine,
  credential: string,
): Promise<ConnectionCheck> {
  return requestValidated(
    `${ADDRESS}/connection`,
    withBody("PUT", { engine, credential }),
    isCheck,
  );
}

/** Remove the stored key or address, which switches web search off. */
export function removeConnection(): Promise<WebSearch> {
  return requestValidated(
    `${ADDRESS}/connection`,
    { method: "DELETE" },
    isWebSearch,
  );
}

export function switchWebSearch(enabled: boolean): Promise<WebSearch> {
  return requestValidated(
    `${ADDRESS}/enabled`,
    withBody("PUT", { enabled }),
    isWebSearch,
  );
}

/** What is typed for a limit: a number, or what the server says is none. */
const typed = (text: string) =>
  /^\d{1,9}$/.test(text.trim()) ? Number(text.trim()) : text;

export function saveLimits(
  perWork: string,
  perMonth: string,
): Promise<WebSearch> {
  return requestValidated(
    `${ADDRESS}/limits`,
    withBody("PUT", {
      per_work: typed(perWork),
      per_month: perMonth.trim() === "" ? null : typed(perMonth),
    }),
    isWebSearch,
  );
}

/** Search for words now, which counts as one search. */
export function testWebSearch(
  words: string,
  signal: AbortSignal,
): Promise<WebTest> {
  return requestValidated(
    `${ADDRESS}/test`,
    { ...withBody("POST", { words }), signal },
    isTest,
  );
}

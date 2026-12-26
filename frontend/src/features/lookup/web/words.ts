/** How it is with web search, in words. */

import type { ComponentProps } from "react";
import type ConnectionBox from "@/components/ConnectionBox";
import { dayAndMonth } from "@/lib/dates";
import { isConnected, type Engine, type WebSearch } from "./api";
import type { WebConnection } from "./useWebConnection";

type Words = Pick<
  ComponentProps<typeof ConnectionBox>,
  "state" | "title" | "more"
>;

const count = (number: number) => number.toLocaleString("en-GB");
const times = (number: number) =>
  number === 1 ? "1 time" : `${count(number)} times`;

/** What a user may want to know before opening it. */
export function webSearchNote(web: WebSearch): string {
  return isConnected(web)
    ? `With ${web.engine === "tavily" ? "Tavily" : "your SearXNG"}, only for the Curator`
    : "For works that no source has";
}

/** The same in the first-time setup. */
export function aboutWebSearch(web: WebSearch): string {
  return isConnected(web)
    ? `For works that no source has. Uses ${web.engine === "tavily" ? "Tavily" : "your SearXNG"}`
    : "For works that no source has, such as sketches. Off until you add it";
}

/** How often it may search. */
function limits({ per_work, per_month }: WebSearch): string {
  const month = per_month === null ? "" : `, and ${times(per_month)} a month`;
  return `When no source has a work, the Curator may search ${times(per_work)} for it${month}.`;
}

const NONE: Record<Engine, Words> = {
  tavily: {
    state: "none",
    title: "No key yet",
    more: "Artwall checks it as soon as it is here. It stays on your Artwall server.",
  },
  searxng: {
    state: "none",
    title: "No address yet",
    more: "Artwall tries it as soon as it is here.",
  },
};
const CHECKING: Record<Engine, Words> = {
  tavily: {
    state: "busy",
    title: "Checking your key…",
    more: "This uses none of your searches.",
  },
  searxng: {
    state: "busy",
    title: "Trying the address…",
    more: "Looking for SearXNG there.",
  },
};
const REFUSED: Words = {
  state: "trouble",
  title: "Tavily does not accept this key",
  more: "Copy it again. It starts with tvly-.",
};

/** How it is with the key or the address. */
export function connectionWords(
  web: WebSearch,
  { engine, check }: WebConnection,
): Words {
  switch (check.state) {
    case "checking":
      return CHECKING[engine];
    case "refused":
      return REFUSED;
    case "no-json":
      return {
        state: "trouble",
        title: "SearXNG answers, but not in a form Artwall can read",
        more: "Add json under formats in its settings.yml, then restart it.",
      };
    case "nothing-there":
      return {
        state: "trouble",
        title: "Nothing answers at this address",
        more: "Check it, and whether SearXNG is on.",
      };
    case "unknown":
      return {
        state: "trouble",
        title:
          engine === "tavily"
            ? "The key is not checked yet"
            : "The address is not checked yet",
        more: check.reason,
      };
    case "none":
      if (engine !== web.engine) {
        return NONE[engine];
      }
      if (web.key_refused) {
        return REFUSED;
      }
      return isConnected(web)
        ? {
            state: "connected",
            title:
              engine === "tavily" ? "Your key works" : "Your SearXNG answers",
            more: limits(web),
          }
        : NONE[engine];
  }
}

/** What leaves the user's home. */
export const SENDS: Record<Engine, string> = {
  tavily:
    "Words such as the artist and the title go to Tavily. Your pictures never do.",
  searxng:
    "Words such as the artist and the title go to the search engines that your SearXNG asks. Your pictures never do.",
};

/** How much was searched this month, and what the service allows. */
export function usedWords(web: WebSearch, engine: Engine): string {
  const counted = `${count(web.used_this_month)} used this month, counted by Artwall. It starts again on ${dayAndMonth(web.starts_again)}.`;
  const inUse = engine === web.engine;
  if (engine === "tavily") {
    const free = "Tavily gives 1,000 a month for free.";
    // The server only tells the count of the service that is in use.
    return inUse ? `${counted} ${free}` : free;
  }
  const free =
    "Your own SearXNG has no limit. The search engines behind it do, so Artwall leaves a few seconds between searches.";
  return inUse && web.per_month !== null ? `${counted} ${free}` : free;
}

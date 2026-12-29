/** How it is with web search, in words. */

import type { ComponentProps } from "react";
import type ConnectionBox from "@/components/ConnectionBox";
import { isConnected, type Engine, type WebSearch } from "./api";
import type { WebSearchWords } from "./messages";
import type { WebConnection } from "./useWebConnection";

type Words = Pick<
  ComponentProps<typeof ConnectionBox>,
  "state" | "title" | "more"
>;

/** The service that searches the web, once there is a key or an address that works. */
export const engineInUse = (web: WebSearch): Engine | null =>
  isConnected(web) ? web.engine : null;

/** How it is with the key or the address. */
export function connectionWords(
  web: WebSearch,
  { engine, check }: WebConnection,
  { state: words }: WebSearchWords,
): Words {
  switch (check.state) {
    case "checking":
      return { state: "busy", ...words.checking[engine] };
    case "refused":
      return { state: "trouble", ...words.refused };
    case "no-json":
      return { state: "trouble", ...words.notJson };
    case "nothing-there":
      return { state: "trouble", ...words.nothingThere };
    case "unknown":
      return {
        state: "trouble",
        title: words.notChecked[engine],
        more: check.reason,
      };
    case "none":
      if (engine === web.engine && web.key_refused) {
        return { state: "trouble", ...words.refused };
      }
      return engine === web.engine && isConnected(web)
        ? {
            state: "connected",
            title: words.works[engine],
            more: words.limits(web),
          }
        : { state: "none", ...words.none[engine] };
  }
}

/** How much was searched this month, and what the service allows. */
export function usedWords(
  web: WebSearch,
  engine: Engine,
  { limits }: WebSearchWords,
): string {
  // The server only tells the count of the service that is in use. A SearXNG without
  // a limit needs none.
  const counts =
    engine === web.engine && (engine === "tavily" || web.per_month !== null);
  return counts
    ? `${limits.used(web)} ${limits.free[engine]}`
    : limits.free[engine];
}

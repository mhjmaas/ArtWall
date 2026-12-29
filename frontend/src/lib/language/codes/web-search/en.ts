import type { WordsOf } from "@/lib/language/codes/list";
import { english } from "@/lib/language/writing";

const { number } = english;

/** The service that searches the web, where a sentence starts with it. */
const theService = (service: string) =>
  service === "searxng" ? "Your SearXNG" : "Tavily";

export const webSearch: WordsOf<"web-search"> = {
  "web-search-off": "Web search was switched off.",
  "web-search-not-set-up": "Web search needs a key or an address first.",
  "web-search-unreadable": ({ file }) =>
    `The settings in ${file} could not be read.`,
  "web-search-not-stored": "The settings of web search could not be stored.",
  "web-searches-spent": "The web searches for this month are used up.",
  "web-search-works": ({ title, site }) =>
    `It works. First page: ${title || "Untitled"}, on ${site}.`,
  "web-search-found-nothing": ({ words }) =>
    `It answers, but found nothing for “${words}”. Try other words.`,
  "whole-number-not-accepted": ({ most }) =>
    `Enter a whole number from 1 to ${number(most)}.`,
  "tavily-key-refused": "Tavily does not accept this key.",
  "tavily-credits-spent": "Tavily says that its credits are used up.",
  "tavily-has-problem": "Tavily could not be reached. Try again later.",
  "searxng-address-not-complete":
    "Enter a complete address, such as http://192.168.1.20:8080.",
  "searxng-address-has-password":
    "Enter the address without a name or password.",
  "searxng-address-has-more":
    "Enter the address without what comes after a ? or #.",
  "searxng-not-json": "SearXNG answers, but not in a form Artwall can read.",
  "searxng-not-there": "Nothing answers at the address of your SearXNG.",
  "searxng-has-problem": "Your SearXNG has a problem now. Try again later.",
  "search-engines-silent":
    "The search engines that your SearXNG asks did not answer. Try again later.",
  "web-service-busy": ({ service }) =>
    `${theService(service)} is busy. Try again later.`,
  "web-service-slow": ({ service }) =>
    `${theService(service)} took too long to answer.`,
  "web-service-unreachable": ({ service }) =>
    `${theService(service)} could not be reached.`,
  "page-is-something-else": ({ site }) =>
    `${site} has something else there than a page.`,
};

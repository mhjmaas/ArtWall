import type { WordsOf } from "@/lib/language/codes/list";
import { dutch } from "@/lib/language/writing";

const { number } = dutch;

const theService = (service: string) =>
  service === "searxng" ? "Je SearXNG" : "Tavily";

export const webSearch: WordsOf<"web-search"> = {
  "web-search-off": "Zoeken op het web is uitgezet.",
  "web-search-not-set-up":
    "Zoeken op het web heeft eerst een sleutel of een adres nodig.",
  "web-search-unreadable": ({ file }) =>
    `De instellingen in ${file} konden niet worden gelezen.`,
  "web-search-not-stored":
    "De instellingen voor zoeken op het web konden niet worden opgeslagen.",
  "web-searches-spent":
    "De zoekopdrachten op het web zijn op voor deze maand.",
  "web-search-works": ({ title, site }) =>
    `Het werkt. Eerste pagina: ${title || "Zonder titel"}, op ${site}.`,
  "web-search-found-nothing": ({ words }) =>
    `Er komt antwoord, maar er is niets gevonden voor “${words}”. Probeer andere woorden.`,
  "whole-number-not-accepted": ({ most }) =>
    `Vul een heel getal in van 1 tot en met ${number(most)}.`,
  "tavily-key-refused": "Tavily accepteert deze sleutel niet.",
  "tavily-credits-spent": "Tavily zegt dat je tegoed daar op is.",
  "tavily-has-problem":
    "Tavily was niet bereikbaar. Probeer het later opnieuw.",
  "searxng-address-not-complete":
    "Vul een volledig adres in, zoals http://192.168.1.20:8080.",
  "searxng-address-has-password":
    "Vul het adres in zonder naam of wachtwoord.",
  "searxng-address-has-more":
    "Vul het adres in zonder wat er na een ? of # komt.",
  "searxng-not-json":
    "SearXNG antwoordt, maar niet in een vorm die Artwall kan lezen.",
  "searxng-not-there": "Op het adres van je SearXNG geeft niets antwoord.",
  "searxng-has-problem":
    "Je SearXNG heeft nu een probleem. Probeer het later opnieuw.",
  "search-engines-silent":
    "De zoekmachines die je SearXNG gebruikt, gaven geen antwoord. Probeer het later opnieuw.",
  "web-service-busy": ({ service }) =>
    `${theService(service)} heeft het druk. Probeer het later opnieuw.`,
  "web-service-slow": ({ service }) =>
    `${theService(service)} deed te lang over een antwoord.`,
  "web-service-unreachable": ({ service }) =>
    `${theService(service)} was niet bereikbaar.`,
  "page-is-something-else": ({ site }) =>
    `${site} heeft daar iets anders dan een pagina.`,
};

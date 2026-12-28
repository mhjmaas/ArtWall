import type { WordsOf } from "@/lib/language/codes/list";
import { inside, named } from "@/lib/language/sources/nl";
import { dutch } from "@/lib/language/writing";

const { number } = dutch;

export const curatorFailures: WordsOf<"curator-failures"> = {
  "source-not-searched": ({ source, why }) =>
    `Kon niet zoeken ${inside(source)}: ${why}`,
  "sources-not-searched": ({ why }) =>
    `Kon niet zoeken in de bronnen: ${why}`,
  "works-not-listed": ({ source, why }) =>
    `Kon geen lijst van werken krijgen van ${named(source)}: ${why}`,
  "artist-not-listed": ({ why }) =>
    `Kon de werken van een kunstenaar niet doorkijken: ${why}`,
  "own-picture-not-looked-at": ({ why }) =>
    `Kon een afbeelding niet bekijken: ${why}`,
  "result-not-looked-at": ({ why }) =>
    `Kon een gevonden afbeelding niet bekijken: ${why}`,
  "pictures-not-compared": ({ why }) =>
    `Kon geen afbeeldingen vergelijken: ${why}`,
  "article-not-read": ({ why }) =>
    `Kon niet over dit werk lezen op Wikipedia: ${why}`,
  "description-not-looked-for": ({ why }) =>
    `Kon in WikiArt niet naar een beschrijving zoeken: ${why}`,
  "web-not-searched": ({ why }) => `Kon niet zoeken op het web: ${why}`,
  "page-not-read": ({ why }) => `Kon een pagina niet lezen: ${why}`,
  "asked-for-nothing-there":
    "Vroeg om iets wat er niet is, en probeert het anders",
  "details-not-accepted":
    "De gegevens kwamen niet door de controle van Artwall, dus de Curator verbetert ze",
  "lists-not-accepted":
    "Het voorstel kwam niet door de controle van Artwall, dus de Curator verbetert het",
  "wikiart-too-early": "Wilde WikiArt al vragen, maar dat komt na de andere bronnen",
  "wikipedia-too-early":
    "Wilde Wikipedia al vragen, maar dat komt na de andere bronnen",
  "web-too-early": "Wilde al op het web zoeken, maar dat komt na de bronnen",
};

const SPENT = "WikiArt is dit uur zo vaak gevraagd als het toestaat";

/** Some told the model what to do next, which users read here as what the Curator does. */
export const curatorReasons: WordsOf<"curator-reasons"> = {
  "picture-not-readable": "De afbeelding kon niet worden gelezen.",
  "result-without-picture": "Dit resultaat heeft geen afbeelding.",
  "took-too-long": "Het duurde te lang.",
  "no-source-on": "Er staat geen bron aan.",
  "no-words": "Er zijn geen woorden om naar te zoeken.",
  "wikiart-spent": `${SPENT}.`,
  "no-time-for-source": ({ source }) =>
    `Er was geen tijd meer om ${named(source)} iets te vragen.`,
  "no-time-for-web": "Er was geen tijd meer om op een antwoord te wachten.",
  "work-searches-spent": ({ searches }) =>
    searches === 1
      ? "De zoekopdracht voor dit werk is op. De Curator gaat verder met wat er is."
      : `De ${number(searches)} zoekopdrachten voor dit werk zijn op. De Curator gaat verder met wat er is.`,
  "picture-without-page": "Dit is een afbeelding zonder pagina.",
  "enough-pages-read": ({ pages }) =>
    `De Curator las al ${number(pages)} pagina’s, en meer kan niet in één taak.`,
  "site-refuses": ({ site }) => `${site} laat Artwall niets lezen.`,
  "site-busy": ({ site }) => `${site} heeft het druk.`,
  "source-off-then": ({ source }) => `${source} staat uit.`,
  "result-of-wikiart":
    "Dit resultaat komt van WikiArt zelf en heeft de beschrijving dus al.",
  "result-without-names":
    "Dit resultaat heeft geen titel of geen kunstenaar om het mee te vinden.",
  "wikiart-spent-and-waits": `${SPENT}, dus dit werk wacht.`,
  "wikiart-spent-so-save": `${SPENT}. De Curator wacht er niet op.`,
  "picture-without-page-search-again":
    "Dit is een afbeelding zonder pagina. De Curator zoekt een pagina die erover vertelt.",
  "enough-pages-for-work": ({ pages }) =>
    `De Curator las al ${number(pages)} pagina’s voor dit werk, en beslist daarmee.`,
  "go-on-without-web": ({ why }) => `${why} De Curator gaat verder zonder het web.`,
  "read-another-page": ({ why }) => `${why} De Curator leest een andere pagina.`,
  "read-another-website": ({ why }) => `${why} De Curator leest een andere website.`,
};

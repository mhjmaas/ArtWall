import type { WordsOf } from "@/lib/language/codes/list";
import { inside, named } from "@/lib/language/sources/nl";
import { dutch } from "@/lib/language/writing";

const { all, counted, number } = dutch;

const WORKS = { one: "werk", other: "werken" };

export const curatorNow: WordsOf<"curator-now"> = {
  "testing-model": "Test het model voor het eerste werk",
  "reading-details": "Leest de bestandsnaam en de gegevens",
  "looking-at-picture": "Bekijkt je afbeelding",
  "looking-at-result": ({ title, source }) =>
    `Bekijkt de afbeelding van “${title}” van ${named(source)}`,
  "looking-at-untitled-result": ({ source }) =>
    `Bekijkt de afbeelding van een resultaat zonder titel van ${named(source)}`,
  "searching-source": ({ source, words }) =>
    `Zoekt ${inside(source)} naar “${words}”`,
  "searching-sources": ({ words }) => `Zoekt in de bronnen naar “${words}”`,
  "comparing-with-source": ({ source }) =>
    `Vergelijkt je afbeelding met wat ${named(source)} vond`,
  "comparing-with-web": "Vergelijkt je afbeelding met wat er op het web staat",
  "comparing-with-artist": ({ artist }) =>
    `Vergelijkt je afbeelding met werken van ${artist}`,
  "looking-up-artist": ({ artist }) => `Zoekt de werken van ${artist} op`,
  "reading-about": ({ title }) => `Leest over “${title}” op Wikipedia`,
  "reading-about-untitled":
    "Leest over een resultaat zonder titel op Wikipedia",
  "searching-web": ({ words }) => `Zoekt op het web naar “${words}”`,
  "reading-page": ({ site }) => `Leest een pagina op ${site}`,
  "looking-through-folders": "Kijkt door de kunstmappen",
  "looking-through-art": "Kijkt door je kunst",
  "looking-for-art": ({ words }) => `Zoekt in je kunst naar “${words}”`,
  "reading-lists": "Leest de lijsten",
  "saving-details": "Bewaart de gegevens",
};

/** The texts of a work. */
const TEXTS: Partial<Record<string, string>> = {
  title: "de titel",
  description: "de beschrijving",
  notes: "de notities",
  reasons: "de redenen",
};

const found = (works: number) =>
  works === 0 ? "Geen werk" : counted(works, WORKS);

const compared = (others: number) =>
  `De afbeelding vergeleken met ${counted(others, { one: "andere", other: "andere" })}`;

/** What a page of the web told about a work. */
const FACTS: Partial<Record<string, string>> = {
  title: "de titel",
  artist: "de kunstenaar",
  year: "het jaar",
};

export const curatorSteps: WordsOf<"curator-steps"> = {
  "folders-looked-through": "Door de kunstmappen gekeken",
  "works-found": ({ works }) => `${found(works)} gevonden`,
  "works-found-for": ({ works, words }) =>
    `${found(works)} gevonden met “${words}”`,
  "lists-read": "De lijsten gelezen",
  "details-read": ({ title }) => `De gegevens van “${title}” gelezen`,
  "untitled-details-read": "De gegevens van een werk zonder titel gelezen",
  "picture-looked-at": ({ title }) =>
    `De afbeelding van “${title}” bekeken`,
  "untitled-looked-at": "De afbeelding van een werk zonder titel bekeken",
  "result-looked-at": ({ title, source }) =>
    `De afbeelding van “${title}” van ${named(source)} bekeken`,
  "untitled-result-looked-at": ({ source }) =>
    `De afbeelding van een resultaat zonder titel van ${named(source)} bekeken`,
  "source-searched": ({ source, words }) =>
    `Gezocht ${inside(source)} naar “${words}”`,
  "work-recognized": ({ source }) =>
    `Het werk herkend in een afbeelding van ${named(source)}`,
  "artist-looked-through": ({ works, artist, source }) =>
    `${counted(works, WORKS)} van ${artist} ${inside(source)} doorgekeken`,
  "artist-without-works": ({ artist, source }) =>
    `Geen werken van ${artist} gevonden ${inside(source)}`,
  "no-source-lists-artist": ({ artist }) =>
    `Geen bron gevonden met een lijst van werken van ${artist}`,
  "pictures-compared": ({ others }) => compared(others),
  "pictures-compared-in-part": ({ others, left }) =>
    `${compared(others)}, met nog ${number(left)} te gaan`,
  "pictures-compared-and-recognized": ({ others }) =>
    `${compared(others)}, en het werk herkend`,
  "pictures-compared-and-close": ({ others }) =>
    `${compared(others)}, en er een gevonden die er erg op lijkt`,
  "read-about": ({ title, source }) =>
    `Gelezen over “${title}” ${inside(source)}`,
  "read-about-untitled": ({ source }) =>
    `Gelezen over een resultaat zonder titel ${inside(source)}`,
  "nothing-more-about": ({ title }) =>
    `Verder niets gevonden over “${title}” op Wikipedia`,
  "nothing-more-about-untitled":
    "Verder niets gevonden over een resultaat zonder titel op Wikipedia",
  "description-looked-for": ({ title }) =>
    `In WikiArt gezocht naar een beschrijving van “${title}”`,
  "no-description-found": ({ title }) =>
    `Geen beschrijving van “${title}” gevonden in WikiArt`,
  "no-other-source": ({ source }) =>
    `Geen andere bron dan ${source} gevonden om in te zoeken`,
  "web-searched": ({ words }) => `Gezocht op het web naar “${words}”`,
  "work-recognized-on-web": ({ sites }) =>
    sites.length === 1
      ? `Het werk herkend in een afbeelding op ${all(sites)}`
      : `Het werk herkend in afbeeldingen op ${all(sites)}`,
  "page-read": ({ site }) => `Een pagina gelezen op ${site}`,
  "facts-taken": ({ taken }) => {
    const from = taken.map(
      ({ facts, site }) =>
        `${all(facts.map((fact) => FACTS[fact] ?? fact))} van ${site}`,
    );
    return `Overgenomen: ${from.join("; ")}`;
  },
  "details-saved": ({ title }) => `De gegevens van “${title}” opgeslagen`,
  "untitled-details-saved":
    "De gegevens van een werk zonder titel opgeslagen",
  "work-waits-for-wikiart": ({ title }) =>
    `Nog niets opgeslagen: “${title}” wacht tot WikiArt weer beschikbaar is`,
  "untitled-waits-for-wikiart":
    "Nog niets opgeslagen: een werk zonder titel wacht tot WikiArt weer beschikbaar is",
  "goes-on-without-wikiart":
    "Gaat verder zonder WikiArt: WikiArt is dit uur zo vaak gevraagd als het toestaat.",
  "pictures-switched-off":
    "Werkt zonder afbeeldingen, omdat “Laat afbeeldingen zien aan de Curator” uit staat",
  "pictures-missed-in-test":
    "Werkt zonder afbeeldingen, omdat “Het kan afbeeldingen zien” niet lukte in de test",
  "pictures-not-tested":
    "Werkt zonder afbeeldingen, omdat het model niet getest kon worden",
  "texts-translated": ({ parts }) =>
    `Vertaald: ${all(parts.map((part) => TEXTS[part] ?? part))}`,
  "names-translated": "Namen vertaald",
  "translation-refused":
    "De vertaling kwam niet door de controle van Artwall, dus de Curator verbetert die",
  "lists-suggested": ({ styles, tags, collections }) =>
    `${all([
      counted(styles, { one: "stijl", other: "stijlen" }),
      counted(tags, { one: "tag", other: "tags" }),
      counted(collections, { one: "collectie", other: "collecties" }),
    ])} voorgesteld`,
};

import { named } from "@/lib/language/sources/nl";
import { dutch } from "@/lib/language/writing";
import type { en } from "./en";
import type { OriginField } from "./originField";

const { counted, languageName, number } = dutch;

const works = (count: number) =>
  counted(count, { one: "werk", other: "werken" });

const FIELDS: Record<OriginField, string> = {
  title: "titel",
  artist: "kunstenaar",
  year: "jaar",
  style: "stijl",
  description: "beschrijving",
  tags: "tags",
  collections: "collecties",
};

export const nl: typeof en = {
  notes: {
    // The whole name breaks there.
    button: "Notities",
    name: "Notities van de Curator",
    without: {
      notArt:
        "De Curator kijkt alleen naar kunst, en laat dit werk dus met rust.",
      waiting:
        "De Curator heeft dit werk nog niet bekeken. Het staat in de wachtrij.",
      checkedByYou:
        "Je hebt deze gegevens gewijzigd of bevestigd. De Curator verandert nooit wat je zelf invulde.",
      notCurated: "De Curator heeft dit werk nog niet bekeken.",
    },
    considered: (count) => `De Curator overwoog ${works(count)}`,
    untitled: "Zonder titel",
    whatItDid: "Wat de Curator deed",
    openOn: (source) => `Openen bij ${named(source)}`,
    lookItUp: "Zelf opzoeken",
    waiting: "In de wachtrij",
    curateAgain: "Opnieuw cureren",
    looking: (step) =>
      step
        ? `De Curator bekijkt dit werk… ${step}`
        : "De Curator bekijkt dit werk…",
    notStarted: (why) => `De Curator kon niet beginnen. ${why}`,
    translate: (language) => `Vertalen naar het ${languageName(language)}`,
    waitsForTranslation: "Wacht op vertaling",
    notAskedFor: (why) => `De vertaling kon niet worden gevraagd. ${why}`,
  },
  origins: {
    who: { file: "Je bestand", user: "Jij", curator: "Curator" },
    unnamedSource: "Een bron",
    what: (fields, rewrittenFrom) => {
      const names = fields.map((field) => FIELDS[field]);
      const what = [
        ...names,
        ...(rewrittenFrom === null
          ? []
          : [`herschreven op basis van ${named(rewrittenFrom)}`]),
      ].join(", ");
      return `${what.charAt(0).toUpperCase()}${what.slice(1)}`;
    },
    line: (who, what) => `${who}: ${what}`,
  },
  tried: {
    title: (count) =>
      count === 1 ? "Het eerste werk" : `De eerste ${works(count)}`,
    summary: (curated, unmatched) =>
      unmatched
        ? `${number(curated)} gecureerd, ${number(unmatched)} zonder match. De Curator wacht op jou.`
        : `${number(curated)} gecureerd. De Curator wacht op jou.`,
    works: "De geprobeerde werken",
    notLoaded: (why) => `Sommige werken konden niet worden geladen. ${why}`,
  },
};

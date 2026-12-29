import { dutch } from "@/lib/language/writing";
import type { en } from "./en";

const { counted, number } = dutch;

const NOUNS = {
  collections: "collecties",
  folders: "mappen",
  artists: "kunstenaars",
  styles: "stijlen",
  years: "jaren",
  tags: "tags",
};

export const nl: typeof en = {
  drawer: "Filters voor de kunst",
  title: "Filters",
  close: "Filters sluiten",
  loading: "De filters worden geladen…",
  notLoaded: (why) => `De filters konden niet worden geladen. ${why}`,
  tabs: {
    name: "Soort filter",
    names: {
      matches: "Gevonden",
      collections: "Collecties",
      folders: "Mappen",
      artists: "Kunstenaars",
      styles: "Stijlen",
      years: "Jaren",
      tags: "Tags",
      status: "Soort en status",
    },
  },
  // On a phone, there are two more actions beside it.
  order: { count: "Meeste eerst", name: "Van A tot Z" },
  active: {
    title: "Filters die aan staan",
    remove: (name) => `Filter ${name} weghalen`,
    showAll: (count) => `Alle ${number(count)} filters tonen`,
    count: (count) => counted(count, { one: "filter", other: "filters" }),
  },
  search: "Kunst zoeken op titel, kunstenaar of pad",
  matches: {
    title: (words) => `Alles met “${words}”`,
    titles: "Titels",
    kind: "Soort",
    curation: "Curatie",
    all: (count) => `Alle ${number(count)}`,
    showAll: (count, listed) =>
      `Alle ${number(count)} ${NOUNS[listed]} tonen`,
    titlesNotLoaded: (why) => `De titels konden niet worden geladen. ${why}`,
    lookingForTitles: "De titels worden doorzocht…",
    none: (words) =>
      `Niets heet “${words}”. De muur zoekt ook in de namen van bestanden en mappen.`,
  },
  options: {
    none: (listed) => `Nog geen ${NOUNS[listed]}.`,
    noneMatch: (listed, words) =>
      `Geen ${NOUNS[listed]} gevonden met “${words}”. De muur zoekt nog wel in titels, kunstenaars en mappen.`,
    favorites: "Alleen favorieten",
    savedSearch: "Opgeslagen zoekopdracht",
    open: (name) => `${name} openen`,
    about: (count, path, included) =>
      [
        path && `in ${path}`,
        counted(count, { one: "werk", other: "werken" }),
        included && "hoort bij de map eromheen",
      ]
        .filter(Boolean)
        .join(", "),
  },
  folders: {
    inside: (name) => `Mappen in ${name}`,
    allIncluded: "Alles hoort erbij",
  },
  clear: "Wissen",
  curate: "Deze cureren",
  saving: {
    start: "Opslaan als collectie",
    name: "Naam van de collectie",
    save: "Opslaan",
    cancel: "Annuleren",
    saved: (name) => `“${name}” is opgeslagen bij de collecties.`,
    notSaved: (why) => `Opslaan is niet gelukt. ${why}`,
    taken: (name, replace) => (
      <>
        Er is al een opgeslagen zoekopdracht met de naam “{name}”. Kies een
        andere naam, of {replace("vervang die")}
      </>
    ),
    obstacles: {
      favorites:
        "Favorieten kunnen niet in een opgeslagen collectie zitten.",
      "saved-search":
        "Een opgeslagen zoekopdracht kan niet in een andere zitten.",
      untranslated:
        "Wat niet kon worden vertaald, verandert vanzelf en kan dus niet worden opgeslagen.",
    },
  },
  deleting: {
    start: "Zoekopdracht verwijderen",
    question: (name) => `De opgeslagen zoekopdracht “${name}” verwijderen?`,
    worksStay: "De werken blijven.",
    confirm: "Verwijderen",
    keep: "Bewaren",
    deleted: (name) => `“${name}” is verwijderd.`,
    notDeleted: (name, why) => `“${name}” kon niet worden verwijderd. ${why}`,
  },
};

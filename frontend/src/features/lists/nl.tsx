import { dutch } from "@/lib/language/writing";
import type { en } from "./en";

const { all, allCounted, counted, languageName, number, plural } = dutch;

const works = { one: "werk", other: "werken" };
const searches = {
  one: "opgeslagen zoekopdracht",
  other: "opgeslagen zoekopdrachten",
};
const nouns = {
  styles: { one: "stijl", other: "stijlen" },
  tags: { one: "tag", other: "tags" },
  collections: { one: "collectie", other: "collecties" },
};

const worksOrNone = (count: number) =>
  count > 0 ? counted(count, works) : "geen werken";

const UNDONE = "Je kunt dit niet ongedaan maken.";
const COMBINED = "Samenvoegen kun je niet ongedaan maken.";

export const nl: typeof en = {
  part: {
    name: "Stijlen, tags en collecties",
    note: "Waarin de Curator alles indeelt",
    title: "Waarin je kunst is ingedeeld",
    hint: "De Curator kiest alleen uit deze lijsten. Een zin over wat erbij hoort, helpt om goed te kiezen.",
  },
  lists: "Lijsten",
  names: { styles: "Stijlen", tags: "Tags", collections: "Collecties" },
  loading: "De lijsten worden geladen…",
  notLoaded: (why) => `De lijsten konden niet worden geladen. ${why}`,
  notSaved: (why) => `De wijziging kon niet worden opgeslagen. ${why}`,
  count: number,
  fromFiles: "Uit je bestanden",
  inLanguage: (language) => `In het ${languageName(language)}`,
  empty: {
    styles:
      "Nog geen stijlen. Voeg er zelf toe, of haal de beginlijsten terug.",
    tags: "Nog geen tags. Voeg er zelf toe, of haal de beginlijsten terug.",
    collections:
      "Nog geen collecties. Een collectie is je eigen keuze van werken, zoals Rustige avonden, Logeerkamer of Gekozen door de kinderen.",
  },
  add: {
    styles: "Stijl toevoegen",
    tags: "Tag toevoegen",
    collections: "Collectie toevoegen",
  },
  fromScratch: "Leeg beginnen",
  bringBack: "Beginlijsten terughalen",
  entry: {
    name: "Naam",
    description: "Wat hier hoort",
    descriptionExample: "Zeg het in een zin, zoals tegen een mens.",
    emptied: (language, others) => {
      const where =
        others.length === 1
          ? `In het ${languageName(others[0])}`
          : "In andere talen";
      return `Alleen leeg in het ${languageName(language)}. ${where} blijft de tekst staan.`;
    },
    curatorMayUse: "De Curator mag dit gebruiken",
    switched: ({ curator_may_use, from_files }) => {
      if (curator_may_use) {
        return "De Curator voegt werken toe die passen.";
      }
      return from_files
        ? "Deze komt uit je bestanden en staat daarom eerst uit. Alleen jij voegt er werken aan toe."
        : "Alleen jij voegt er werken aan toe.";
    },
    remove: {
      styles: "Deze stijl verwijderen",
      tags: "Deze tag verwijderen",
      collections: "Deze collectie verwijderen",
    },
  },
  sameName: {
    title: {
      styles: "Twee stijlen heten nu hetzelfde.",
      tags: "Twee tags heten nu hetzelfde.",
      collections: "Twee collecties heten nu hetzelfde.",
    },
    yoursAndStarter: (name, yours, starter) =>
      `Jouw “${name}” heeft ${worksOrNone(yours)}, en die uit de beginlijst ${worksOrNone(starter)}. ${COMBINED}`,
    olderAndNewer: (name, older, newer) =>
      `De oudere “${name}” heeft ${worksOrNone(older)}, en de nieuwere ${worksOrNone(newer)}. ${COMBINED}`,
    combine: "Samenvoegen",
    keepBoth: "Allebei houden",
  },
  questions: {
    remove: (list, entry) => {
      const uses = [
        entry.count > 0 && `op ${counted(entry.count, works)}`,
        entry.searches > 0 && `in ${counted(entry.searches, searches)}`,
      ].filter((use) => use !== false);
      const the = { styles: "De stijl", tags: "De tag", collections: "De collectie" };
      const used =
        uses.length > 0
          ? `${the[list]} staat ${all(uses)}.`
          : `${the[list]} hoort bij geen enkel werk.`;
      return {
        title: `${the[list]} “${entry.name}” verwijderen?`,
        text: `${used} ${UNDONE}`,
        confirm: "Verwijderen",
        cancel: "Annuleren",
      };
    },
    combine: (entry, into) => {
      const uses = allCounted(
        [entry.count, works],
        [entry.searches, searches],
      );
      const get = plural(entry.count + entry.searches, {
        one: "krijgt",
        other: "krijgen",
      });
      const what = uses
        ? `${uses} ${get} in plaats daarvan “${into.name}”.`
        : `Geen enkel werk heeft “${entry.name}”.`;
      return {
        title: `“${entry.name}” samenvoegen met “${into.name}”?`,
        text: `${what} ${UNDONE}`,
        confirm: "Samenvoegen",
        cancel: "Annuleren",
      };
    },
    fromScratch: (list, unused) =>
      unused > 0
        ? {
            title: `De ${counted(unused, nouns[list])} verwijderen die bij geen werk ${plural(unused, { one: "hoort", other: "horen" })}?`,
            text: "Die bij je werken horen, blijven. Je kunt dit niet ongedaan maken, maar je kunt de beginlijsten wel terughalen.",
            confirm: "Verwijderen",
            cancel: "Annuleren",
          }
        : {
            title: `Elke ${nouns[list].one} hoort bij een werk.`,
            text: "Verwijder ze één voor één als je ze weg wilt hebben.",
            confirm: null,
            cancel: "Sluiten",
          },
    replace: ({
      added,
      removed,
      described,
      kept_used: used,
      kept_yours: yours,
    }) => {
      const changes = [
        added > 0 && `${number(added)} erbij`,
        removed > 0 && `${number(removed)} zonder werk weg`,
        described > 0 && `${number(described)} met een nieuwe beschrijving`,
      ].filter((change) => change !== false);
      const kept = [
        used > 0 &&
          `${number(used)} die bij je werken ${plural(used, { one: "hoort", other: "horen" })}`,
        yours > 0 && `${number(yours)} die je zelf maakte of veranderde`,
      ].filter((stays) => stays !== false);
      const changed =
        changes.length > 0
          ? `Dit verandert er in je lijsten: ${all(changes)}.`
          : "Er komt niets bij in je lijsten en er gaat niets weg.";
      const stay = kept.length > 0 ? ` Dit blijft zoals het is: ${all(kept)}.` : "";
      return {
        title: "Deze lijsten gebruiken?",
        text: `${changed}${stay} ${UNDONE}`,
        confirm: "Gebruiken",
        cancel: "Annuleren",
      };
    },
  },
  asking: {
    offer: "De Curator om suggesties vragen",
    stop: "Stoppen, en de lijsten houden",
    keep: "De lijsten houden zoals ze zijn",
    canSuggest: "Je model kan lijsten voorstellen die bij je kunst passen.",
    how: "De Curator kijkt eerst door je mappen en afbeeldingen.",
    notStarted: (why) => `De Curator kon niet beginnen. ${why}`,
    notStopped: (why) => `De Curator kon niet worden gestopt. ${why}`,
    notLoaded: (why) =>
      `Wat de Curator voorstelde, kon niet worden geladen. ${why}`,
    notPutAside: (why) => `Het voorstel kon niet worden weggelegd. ${why}`,
    notDismissed: (why) => `De suggestie kon niet worden afgewezen. ${why}`,
  },
  progress: {
    title: "De Curator bekijkt je kunst",
    about:
      "De Curator bepaalt zelf hoeveel er bekeken wordt, en ziet het grootste deel van je kunst.",
    folders: (seen, folders, unseen, small) => (
      <>
        {number(seen)} {small(`van ${number(folders)} mappen`)}
        {unseen(" bekeken")}
      </>
    ),
    share: (percent) => `${percent} procent van de mappen`,
    works: (count, percent) =>
      `${counted(count, works)} bekeken, in mappen met ${percent}% van je kunst`,
    justNow: "Zojuist",
    steps: "Laatste stappen",
    starting: "De Curator begint…",
  },
  review: {
    title: "Het voorstel van de Curator",
    about: ({ sizes, seen, folders }) =>
      `${all([
        counted(sizes.styles, nouns.styles),
        counted(sizes.tags, nouns.tags),
        counted(sizes.collections, nouns.collections),
      ])}, uit ${number(seen)} van je ${number(folders)} mappen. Haal weg wat je niet wilt.`,
    lists: "Voorgestelde lijsten",
    entries: "Wat er in de lijst komt",
    empty: {
      styles: "De Curator stelt geen stijlen voor.",
      tags: "De Curator stelt geen tags voor.",
      collections: "De Curator stelt geen collecties voor.",
    },
    starter: "Beginlijst",
    new: "Nieuw",
    edit: "Bewerken",
    done: "Klaar",
    leftOut: (names) => `Weggelaten uit de beginlijsten: ${names.join(", ")}.`,
    keepsAll: {
      styles: "Alle stijlen uit de beginlijst blijven.",
      tags: "Alle tags uit de beginlijst blijven.",
      collections: "Collecties komen nooit uit de beginlijsten.",
    },
    putBack: "Terugzetten",
    reasonPutBack: "Teruggezet uit de beginlijsten",
    arePutBack: (names) => `Teruggezet: ${names.join(", ")}.`,
    use: "Deze lijsten gebruiken",
    foot: "Wat bij je werken hoort, en wat je zelf maakte of veranderde, blijft. Je kunt later alles veranderen.",
    notCompared: "Artwall kon niet uitrekenen wat er in de lijsten verandert.",
  },
  suggestions: {
    name: "Suggesties van de Curator",
    suggests: {
      styles: (name) => `De Curator stelt een stijl voor: ${name}.`,
      tags: (name) => `De Curator stelt een tag voor: ${name}.`,
      collections: (name) => `De Curator stelt een collectie voor: ${name}.`,
    },
    fits: (list, count) => {
      const fit = plural(count, { one: "past", other: "passen" });
      return list === "styles"
        ? `${counted(count, works)} ${fit} bij geen van je stijlen.`
        : `Dit past bij ${counted(count, works)}.`;
    },
    add: "Toevoegen",
    dismiss: "Nee, bedankt",
  },
};

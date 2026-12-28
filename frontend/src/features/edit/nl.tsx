import { named, opening } from "@/lib/language/sources/nl";
import { dutch } from "@/lib/language/writing";
import type { en } from "./en";

const { all, counted, languageName, number, plural } = dutch;

export const nl: typeof en = {
  lookItUp: "Opzoeken",
  lookAgain: "Opnieuw zoeken",
  closeLookup: "Opzoeken sluiten",
  fields: {
    title: "Titel",
    year: "Jaar",
    artist: "Kunstenaar",
    style: "Stijl",
    kind: "Soort",
    description: "Beschrijving",
    tags: "Tags",
    collections: "Collecties",
  },
  empty: {
    title: "Nog geen titel",
    year: "Onbekend",
    artist: "Onbekend",
    description: "Wat is het weten waard over dit werk?",
    tags: "Tag toevoegen",
    collections: "Collectie toevoegen",
  },
  suggestions: "Suggesties",
  addTag: (name) => `Tag “${name}” toevoegen`,
  addCollection: (name) => `Collectie “${name}” toevoegen`,
  addStyle: (name) => `Stijl “${name}” toevoegen`,
  removeTag: (name) => `Tag ${name} weghalen`,
  removeCollection: (name) => `Uit ${name} halen`,
  asItsFolder: "Zoals de map",
  kindFrom: { folder: "De map", "earlier-folder": "De vorige map" },
  origin: (origin) => {
    switch (origin.type) {
      case "file":
        return "Je bestand";
      case "user":
        return "Jij";
      case "curator":
        return "Curator";
      case "source":
        return origin.name ?? "Een andere bron";
    }
  },
  translated: "Vertaald door de Curator",
  kept: "Zo gelaten door de Curator",
  inLanguage: (language, origin, cutOff) => (
    <>
      {cutOff(origin)}
      <span>, in het {languageName(language)}</span>
    </>
  ),
  origins: (names) => names.join(", "),
  from: (origin) => {
    switch (origin.type) {
      case "file":
        return "Uit je bestand";
      case "user":
        return "Van jou";
      case "curator":
        return "Van de Curator";
      case "source":
        return `Van ${origin.name ? named(origin.name) : "een andere bron"}`;
    }
  },
  onlyIn: (language) => `In het ${languageName(language)}`,
  use: "Gebruiken",
  useFound: {
    title: "Deze titel gebruiken",
    year: "Dit jaar gebruiken",
    artist: "Deze kunstenaar gebruiken",
    style: "Deze stijl gebruiken",
    description: "Deze beschrijving gebruiken",
  },
  newStyle:
    "Staat nog niet bij je stijlen. Als je hem gebruikt, komt hij erbij.",
  undo: "Ongedaan maken",
  undoField: {
    title: "Titel ongedaan maken",
    year: "Jaar ongedaan maken",
    artist: "Kunstenaar ongedaan maken",
    style: "Stijl ongedaan maken",
    description: "Beschrijving ongedaan maken",
  },
  elsewhere: {
    note: "Veranderd sinds jouw wijziging. Als je opslaat, komt die van jou ervoor in de plaats.",
    empty: "Leeg",
    use: {
      title: "De opgeslagen titel gebruiken",
      year: "Het opgeslagen jaar gebruiken",
      artist: "De opgeslagen kunstenaar gebruiken",
      style: "De opgeslagen stijl gebruiken",
      kind: "De opgeslagen soort gebruiken",
      description: "De opgeslagen beschrijving gebruiken",
    },
  },
  sameArtist: {
    ask: (artist) => `Dezelfde kunstenaar als ${artist}?`,
    yes: "Ja, dezelfde",
    calledSo: (artist, language) =>
      `Artwall noemt deze kunstenaar in het ${languageName(language)} ${artist}.`,
    useName: "Deze naam gebruiken",
    allGetIt: (works, language) =>
      plural(works, {
        one: `Dit werk krijgt deze naam in het ${languageName(language)}.`,
        other: `Alle ${number(works)} werken krijgen deze naam in het ${languageName(language)}.`,
      }),
    becomeOne: (more) => {
      const works = counted(more, {
        one: "werk krijgt",
        other: "werken krijgen",
      });
      return more === 0
        ? "Ze worden één kunstenaar. Na het opslaan kun je dit niet meer ongedaan maken."
        : `Ze worden één kunstenaar, en nog ${works} deze naam. Na het opslaan kun je dit niet meer ongedaan maken.`;
    },
    becomeOneCalled: (more, name) => {
      const works = counted(more, {
        one: "werk krijgt",
        other: "werken krijgen",
      });
      return more === 0
        ? `Ze worden één kunstenaar, met de naam ${name}. Na het opslaan kun je dit niet meer ongedaan maken.`
        : `Ze worden één kunstenaar, en nog ${works} de naam ${name}. Na het opslaan kun je dit niet meer ongedaan maken.`;
    },
  },
  foundTags: {
    name: "Gevonden tags",
    add: (tag) => `Tag ${tag} toevoegen`,
    showAll: (count) => `Alle ${number(count)} tonen`,
  },
  result: {
    taken: ({ fields, tags }, source) => {
      const from = `van ${named(source)}`;
      const inFields = counted(fields, { one: "veld", other: "velden" });
      const asTags = counted(tags, { one: "tag", other: "tags" });
      if (fields === 0) {
        return `${asTags} toegevoegd ${from}.`;
      }
      return tags === 0
        ? `${inFields} ingevuld met gegevens ${from}.`
        : `${inFields} ingevuld en ${asTags} toegevoegd, ${from}.`;
    },
    nothingTaken: "Nog niets ingevuld.",
    nothingOfThisTaken: "Nog niets van dit resultaat ingevuld.",
    notSaved: "Nog niet opgeslagen.",
    differs: (values, source) =>
      values === 1
        ? `${opening(source)} heeft één waarde die anders is dan die van jou.`
        : `${opening(source)} heeft ${number(values)} waarden die anders zijn dan die van jou.`,
    matches: (source) =>
      `Je gegevens zijn nu gelijk aan die van ${named(source)}.`,
    nothingDiffers: (source) =>
      `${opening(source)} heeft niets wat anders is dan bij jou.`,
    tagsLeft: "De tags staan bij Tags, om één voor één toe te voegen.",
    fillEmpty: (count) =>
      count === 1
        ? "Het lege veld invullen"
        : `De ${number(count)} lege velden invullen`,
    useAll: "Alles overnemen",
    undoAll: "Alles ongedaan maken",
  },
  back: "Terug",
  save: "Opslaan",
  saved: "Gegevens opgeslagen.",
  savedAsOneArtist: (names) =>
    `Gegevens opgeslagen. ${all(names)} zijn nu één kunstenaar.`,
  noChanges: "Nog geen wijzigingen",
  gone: "Dit werk zit niet meer in je kunstmap, dus de gegevens kunnen niet worden opgeslagen.",
  notSaved: (why) =>
    `De gegevens konden niet worden opgeslagen. Probeer het opnieuw. ${why}`,
  styleNotAdded: (why) => `De stijl kon niet worden toegevoegd. ${why}`,
  noNames: "Artwall kan nu geen bestaande namen voorstellen.",
  draft: {
    title: "Verdergaan met je wijzigingen?",
    text: (count) =>
      `Je hebt hier eerder ${counted(count, { one: "wijziging", other: "wijzigingen" })} gemaakt, en die niet opgeslagen.`,
    textIn: (count, language) =>
      `Je hebt hier eerder ${counted(count, { one: "wijziging", other: "wijzigingen" })} gemaakt, in het ${languageName(language)}, en die niet opgeslagen.`,
    goOn: "Verdergaan",
    drop: () => "Niet bewaren",
  },
};

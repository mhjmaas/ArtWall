import { named, opening } from "@/lib/language/sources/nl";
import { dutch } from "@/lib/language/writing";
import type { en } from "./en";

const { all, number } = dutch;

const OWN_COLLECTION = "De eigen collectie, met beschrijvingen";
const OWN_COLLECTION_OFTEN = "De eigen collectie, vaak met een beschrijving";

export const nl: typeof en = {
  part: {
    name: "Bronnen voor gegevens",
    title: "Waar gegevens vandaan komen",
    hint: "Hier zoeken jij en de Curator titels, kunstenaars en jaren op.",
    note: "Waar gegevens worden opgezocht",
    inUse: (sources, web) => {
      const inUse =
        sources > 0 ? `${number(sources)} in gebruik` : "Geen in gebruik";
      return web ? `${inUse}, en zoeken op het web` : inUse;
    },
  },
  all: "Alle bronnen",
  list: "Bronnen",
  loading: "De bronnen worden geladen…",
  notLoaded: (why) => `De bronnen konden niet worden geladen. ${why}`,
  groups: {
    museums: {
      title: "Musea en open collecties",
      line: "Hier zoekt Artwall altijd.",
    },
    last: {
      title: "Als die geen match hebben",
      line: "Hier zoekt de Curator pas als laatste.",
    },
    descriptions: {
      title: "Voor beschrijvingen",
      line: "Als een werk gevonden is.",
    },
    asking: {
      title: "Wie het vraagt",
      line: "Sommige bronnen willen dat weten.",
    },
  },
  goodFor: {
    wikidata: "Kunst uit musea over de hele wereld",
    "art-institute-of-chicago": OWN_COLLECTION,
    "the-met": "De eigen collectie",
    "cleveland-museum-of-art": OWN_COLLECTION,
    rijksmuseum: OWN_COLLECTION,
    wikiart: "Bekende kunstenaars, met stijlen",
    wikipedia: "Wat er staat over bekende werken",
  },
  goodForInSetup: {
    "art-institute-of-chicago": OWN_COLLECTION_OFTEN,
    "cleveland-museum-of-art": OWN_COLLECTION_OFTEN,
    rijksmuseum: OWN_COLLECTION_OFTEN,
    wikipedia: "Vooral voor betere beschrijvingen van bekende werken",
  },
  wikiArtInSetup: (hasKey) =>
    hasKey
      ? "Bekende kunstenaars, met stijlen. Gebruikt je sleutels"
      : "Bekende kunstenaars, met stijlen. Vraagt gratis sleutels",
  addedByYou: "Door jou toegevoegd",
  setUp: "Instellen",
  use: (source) => `${opening(source)} gebruiken`,
  on: "Aan",
  off: "Uit",
  notSwitched: (source, why) =>
    `${opening(source)} kon niet worden aan- of uitgezet. ${why}`,
  about: {
    wikiArt:
      "Ingebouwd en gratis, maar het vraagt om twee eigen sleutels. Artwall leest titels, kunstenaars, jaren, stijlen, tags en beschrijvingen van WikiArt en bewaart een link naar de pagina.",
    wikipedia: [
      "Ingebouwd en gratis, en vooral bedoeld voor betere beschrijvingen. Als een werk in een andere bron gevonden is, leest de Curator wat Wikipedia erover zegt. Daar komt een korte beschrijving van, met een link naar het artikel.",
      "Veel bekende werken hebben een artikel, maar de meeste andere niet. De Curator zoekt alleen in Wikipedia naar een werk als geen andere bron het heeft. Artwall vraagt Wikipedia niet vaker iets dan het Wikidata mag vragen.",
    ],
    rijksmuseum:
      "Ingebouwd en gratis, dus je hoeft niets in te stellen. Artwall leest titels, kunstenaars, jaren, tags, beschrijvingen en afbeeldingen uit de eigen collectie van het museum en bewaart een link naar de pagina. Van veel werken die minder bekend zijn, is er alleen een titel en beschrijving in het Nederlands.",
    builtIn: (source) =>
      `Ingebouwd en gratis, dus je hoeft niets in te stellen. Artwall leest titels, kunstenaars, jaren, stijlen en afbeeldingen van ${named(source)} en bewaart een link naar de pagina.`,
    museum: (hasDescriptions) =>
      hasDescriptions
        ? "Gratis en zonder sleutel. Artwall leest titels, kunstenaars, jaren, beschrijvingen en afbeeldingen uit de eigen collectie van het museum en bewaart een link naar de pagina."
        : "Gratis en zonder sleutel. Artwall leest titels, kunstenaars, jaren en afbeeldingen uit de eigen collectie van het museum en bewaart een link naar de pagina.",
    yours:
      "Deze heb je zelf toegevoegd. Artwall doorzoekt hem samen met de andere, en bewaart een link naar de pagina.",
    another:
      "Elke openbare API werkt, zonder code. Vertel Artwall waar het moet zoeken, en in welke velden de titel, de kunstenaar enzovoort staan.",
  },
  reading: {
    title: "Hoe Artwall dit leest",
    name: "Naam",
    key: "API-sleutel, als die nodig is",
    searchAddress: "Zoekadres",
    resultsPath: "Resultaten staan in",
    detailsAddress: "Adres voor details, als dat apart is",
    empty: {
      name: "De naam van het museum",
      detailsAddress: "Zelfde als zoeken",
      detail: "Niet aanwezig",
    },
    noKeyNeeded: "Geen sleutel nodig",
    keyStored: "Er is een sleutel opgeslagen",
    removeKey: "Opgeslagen sleutel verwijderen",
    keepKey: "Opgeslagen sleutel bewaren",
    aboutAddresses:
      "In een adres staat {query} voor de woorden om naar te zoeken, {id} voor de ID van een resultaat en {key} voor de API-sleutel. Een sleutel die daar geen plek heeft, gaat mee als de header X-Api-Key.",
    fields: "Velden die Artwall gebruikt",
    details: {
      title: "Titel",
      artist: "Kunstenaar",
      year: "Jaar",
      style: "Stijl",
      description: "Beschrijving",
      tags: "Tags",
      picture: "Afbeelding",
      link: "Link",
    },
    aboutFields:
      "Een veld, een pad zoals tags[].term, of een adres met velden erin, zoals https://museum.example/{image_id}.jpg.",
  },
  limits: {
    title: "Hoe vaak Artwall iets vraagt",
    perMinute: "Vragen per minuut",
    atOnce: "Tegelijk",
    perHour: "Vragen per uur",
    restore: "Standaard herstellen",
    header: "Extra header, als de bron erom vraagt",
    headerExample: "Naam, zoals AIC-User-Agent",
    headerValue: "De waarde ervan",
    aboutHeader:
      "{contact} wordt je contactadres, of de projectpagina van Artwall.",
  },
  test: {
    title: "Probeer het",
    words: "Woorden om naar te zoeken",
    run: "Bron testen",
    running: "Testen…",
    notTried: "Nog niet geprobeerd. Er klopt iets niet in het formulier.",
    failed: (why) => `De test kon niet worden uitgevoerd. ${why}`,
  },
  own: {
    add: "Bron toevoegen",
    addLine: "Elke openbare API, zonder code",
    title: "Nieuwe bron",
    note: "De sleutel blijft op je Artwall-server.",
    saveNew: "Bron toevoegen",
    save: "Bron opslaan",
    added: "Bron toegevoegd.",
    saved: "Bron opgeslagen.",
    notSaved: (why) => `De bron kon niet worden opgeslagen. ${why}`,
    remove: "Deze bron verwijderen",
    removed: (source) => `${opening(source)} is verwijderd.`,
    notRemoved: (source, why) =>
      `${opening(source)} kon niet worden verwijderd. ${why}`,
    question: {
      title: (source) => `${opening(source)} verwijderen?`,
      text: (hasKey) =>
        hasKey
          ? "De instellingen en de sleutel worden verwijderd. Je werken houden hun gegevens."
          : "De instellingen worden verwijderd. Je werken houden hun gegevens.",
      keep: "Bewaren",
      remove: "Verwijderen",
    },
  },
  contact: {
    title: "Je contactadres",
    about:
      "Sommige bronnen willen weten wie er iets vraagt, zodat ze je kunnen bereiken als er iets misgaat. Zonder jouw adres krijgen ze dat van de projectpagina van Artwall.",
    address: "E-mailadres, als je wilt",
    example: "jij@voorbeeld.nl",
    loading: "Laden…",
    notGiven: "Niet ingevuld",
    notLoadedShort: "Kon niet worden geladen",
    notLoaded: (why) => `Het contactadres kon niet worden geladen. ${why}`,
    saved: "Contactadres opgeslagen.",
    removed: "Contactadres verwijderd.",
    receivers: "Wie het krijgt",
    received: ([first, ...others]) =>
      first === undefined
        ? "Geen enkele bron krijgt het nu."
        : `${all([opening(first), ...others.map(named)])}.`,
  },
  keys: {
    add: "WikiArt toevoegen",
    signUp: "Maak een gratis account bij WikiArt en open de pagina met je sleutels.",
    get: (unseen) => (
      <>
        Sleutels ophalen
        {unseen(", opent in een nieuw tabblad")}
      </>
    ),
    copy: "Kopieer beide sleutels hierheen.",
    access: "Access code",
    secret: "Secret code",
    stored: "Er is een sleutel opgeslagen",
    remove: "Opgeslagen sleutels verwijderen",
    checking: {
      title: "Je sleutels worden gecontroleerd…",
      more: "Artwall meldt zich aan bij WikiArt.",
    },
    accepted: "Je sleutels werken",
    keysStored: "Je sleutels zijn opgeslagen",
    refused: {
      title: "WikiArt accepteert deze sleutels niet",
      more: "Kopieer ze allebei opnieuw. De eerste of laatste letter valt er makkelijk af.",
    },
    notChecked: "De sleutels zijn nog niet gecontroleerd",
    notRemoved: (why) => `De sleutels konden niet worden verwijderd. ${why}`,
    none: {
      title: "Nog geen sleutels",
      more: "Artwall controleert ze zodra ze er allebei staan. Ze blijven op je Artwall-server.",
    },
    half: {
      title: "Vul beide sleutels in",
      more: "Artwall controleert ze zodra ze er allebei staan. Tot dan gebruikt het de opgeslagen sleutels.",
    },
    limits: (perHour, hasCurator) => {
      const often = `WikiArt antwoordt ${number(perHour)} keer per uur, gratis.`;
      return hasCurator
        ? `${often} De Curator zoekt hier als de andere bronnen geen match hebben.`
        : often;
    },
  },
};

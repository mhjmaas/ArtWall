import { dutch } from "@/lib/language/writing";
import type { en } from "./en";

const { counted, number } = dutch;

const works = { one: "werk", other: "werken" };

const tried = (count: number) =>
  count === 1 ? "je kunstwerk" : counted(count, works);

const CHOSEN_ELSEWHERE =
  "Je kunstmap kies je waar Artwall is geïnstalleerd, niet hier.";
const FILE_HANDLING =
  "Artwall verandert of verplaatst je bestanden niet bij het bekijken van je kunst of het bewerken van gegevens. Je kunt in de app wel zelf een heel werk verwijderen.";

const ASKS_LANGUAGE = "Welke taal wil je gebruiken?";
const LANGUAGE_LATER = "Je kunt dit later veranderen in Instellingen.";

const steps: (typeof en)["steps"] = {
  language: {
    found: { question: ASKS_LANGUAGE, text: LANGUAGE_LATER },
    asHomeAssistant: {
      question: ASKS_LANGUAGE,
      text: "Home Assistant staat in het Nederlands, dus Artwall begint daar ook mee.",
      note: LANGUAGE_LATER,
    },
  },
  folders: {
    empty: {
      question: "Je kunstmap is nog leeg",
      text: "Dat geeft niet. Voeg nu je eerste afbeelding toe, of ga verder en voeg later kunst toe.",
      more: CHOSEN_ELSEWHERE,
      note: FILE_HANDLING,
    },
    firstPicture: (inFolder) => ({
      question: "Je eerste afbeelding hangt",
      text: inFolder
        ? "De map is gemarkeerd, zoals je bij het toevoegen zei. Je kunt dat hier veranderen, of nog een afbeelding toevoegen."
        : "Wat het is, kun je veranderen op de pagina van het werk. Je kunt ook nog een afbeelding toevoegen.",
      note: FILE_HANDLING,
    }),
    question: "In welke mappen zit kunst?",
    scanning:
      "Artwall kijkt je kunstmap door. Daarna markeer je de mappen met kunst, of alles in één keer.",
    found: (pictures) =>
      `Artwall vond ${pictures === null ? "je" : number(pictures)} afbeeldingen. Markeer de mappen met kunst, of alles in één keer.`,
    more: "Al het andere telt als overig. Het hangt ook aan je muur, maar de Curator kijkt er nooit naar.",
    note: `${CHOSEN_ELSEWHERE} ${FILE_HANDLING}`,
  },
  frame: {
    connected: {
      question: "Je Frame is verbonden",
      text: "Je kunt nu elk werk erheen sturen, rechtstreeks vanaf de pagina van het werk.",
      more: "In Instellingen kun je later het adres veranderen of een andere Frame toevoegen.",
    },
    none: {
      question: "Heb je een Frame-tv?",
      text: "Verbind je Samsung The Frame, dan kun je elk werk erheen sturen, rechtstreeks vanaf de pagina van het werk.",
      more: "Je kunt dit overslaan. Je muur werkt ook zonder tv, en je kunt er later een verbinden in Instellingen.",
    },
  },
  model: {
    question: "Wie doet het werk?",
    text: "De Curator is een taalmodel dat je verbindt. Het stelt voor hoe je je kunst indeelt, zoekt werken op en vult in wat het vindt.",
    more: "Je kunt dit overslaan. Artwall werkt ook zonder, en je kunt gegevens zelf bewerken en opzoeken.",
  },
  sources: (hasModel) => ({
    question: "Waar komen gegevens vandaan?",
    text: hasModel
      ? "De Curator zoekt titels, kunstenaars en jaren op in deze bronnen, in plaats van ernaar te raden. Dat kun jij ook, als je een werk bewerkt."
      : "Als je een werk bewerkt, kan Artwall de titel, de kunstenaar en het jaar opzoeken in deze bronnen.",
    more: `WikiArt vraagt om gratis eigen sleutels, en kent vaak ook de stijl van een werk. De andere werken meteen. Wikipedia is er vooral voor betere beschrijvingen, als een werk eenmaal gevonden is.${hasModel ? " Zoeken op het web blijft uit tot je het toevoegt." : ""}`,
  }),
  lists: (hasModel) => ({
    question: "Hoe wil je het indelen?",
    text: hasModel
      ? "Laat de Curator lijsten voorstellen die bij je kunst passen, of begin met deze stijlen en tags."
      : "Begin met deze stijlen en tags, en voeg je eigen collecties toe.",
    more: "De Curator kiest alleen uit deze lijsten. Een zin over wat erbij hoort, helpt om goed te kiezen.",
  }),
  ready: (hasModel, hasArt) => ({
    question: hasModel && hasArt ? "De Curator kan beginnen" : "Je muur is klaar",
    text: "Je kunt dit later allemaal veranderen in Instellingen.",
    note: hasArt
      ? "Nieuwe kunst? Voeg die toe vanaf de muur, of kopieer die naar je kunstmap."
      : undefined,
  }),
  trying: (count, more) => ({
    question: "Kijk hoe het gaat",
    text: more
      ? `De Curator probeert eerst ${tried(count)}, zodat je elke stap kunt volgen voordat de rest aan de beurt is.`
      : `De Curator bekijkt ${tried(count)}, en je kunt elke stap volgen.`,
    points: [
      "De Curator leest de bestandsnaam en bekijkt de afbeelding.",
      "De Curator zoekt in je bronnen en vergelijkt hun afbeeldingen met die van jou.",
      "Een titel, kunstenaar en jaar komen alleen van een werk dat zeker klopt.",
      "De Curator kiest een stijl en tags uit je lijsten, en vertelt waarom.",
    ],
    note: "Je kunt deze pagina verlaten. De Curator gaat door, en je bestanden veranderen nooit.",
  }),
  tried: (count, more) => ({
    question: "Hoe ging het?",
    text: `Bekijk wat de Curator met ${tried(count)} deed${more ? ", voordat de rest aan de beurt is" : ""}.`,
  }),
};

export const nl: typeof en = {
  steps,
  notLoaded: (why) => `De setup kon niet worden geladen. ${why}`,
  step: (step, count) => `Stap ${step} van ${count}`,
  tryingCurator: "De Curator uitproberen",
  back: "Terug",
  skip: "Nu overslaan",
  next: "Volgende",
  later: "Later afmaken",
  firstPicture: {
    title: "Begin met je eerste afbeelding",
    fromDevice: {
      title: "Van dit apparaat",
      text: "Een foto of afbeelding die je hebt. Je kunt hem bijsnijden voor je Frame en zeggen wat het is.",
    },
    fromFolder: {
      title: "Uit je kunstmap",
      text: "Kopieer je kunst erheen. Artwall merkt dat vanzelf, en dan markeer je hier de mappen.",
    },
    expected: (strong) => (
      <>
        {strong("Had je hier kunst verwacht?")} Kijk eerst of de schijf met je
        kunst is aangesloten, voordat je iets toevoegt.
      </>
    ),
  },
  noPictures: "Nog geen afbeeldingen",
  scan: {
    title: "Artwall kijkt je afbeeldingen door",
    text: "Als dat klaar is, kun je de mappen markeren. Met 80.000 afbeeldingen duurt dat ongeveer 15 minuten.",
    found: (pictures, small) => (
      <>
        {number(pictures)} {small("afbeeldingen gevonden")}
      </>
    ),
    toFrame: "Intussen je Frame verbinden",
  },
  sources: {
    title: "Bronnen om in te zoeken",
    hint: "Artwall zoekt van boven naar beneden. Je kunt later andere toevoegen.",
  },
  proposal: {
    offer: "De Curator lijsten laten voorstellen",
    stop: "Stoppen, en de beginlijsten gebruiken",
    keep: "De beginlijsten gebruiken",
  },
  ready: {
    title: "Klaar om te beginnen",
    label: "Je setup",
    change: "Wijzigen",
    changeOne: (part) => `${part} wijzigen`,
    parts: {
      language: "Taal",
      art: "Kunst",
      frame: "Frame",
      model: "Model",
      lists: "Lijsten",
      sources: "Bronnen",
    },
    notConnected: "Niet verbonden",
    works: (count) => counted(count, works),
    lists: (styles, tags, collections) =>
      [
        counted(styles, { one: "stijl", other: "stijlen" }),
        counted(tags, { one: "tag", other: "tags" }),
        counted(collections, { one: "collectie", other: "collecties" }),
      ].join(", "),
    sources: (names, hasWebSearch) =>
      [...names, ...(hasWebSearch ? ["zoeken op het web"] : [])].join(", ") ||
      "Geen",
    next: {
      curatorWaits:
        "De Curator begint met het eerste kunstwerk dat je toevoegt.",
      addPicture:
        "Voeg nu je eerste afbeelding toe, of doe dat later vanaf de muur.",
      curates:
        "De Curator werkt op de achtergrond, en je kunt hem pauzeren. Wat je zelf invult, verandert nooit.",
      byHand: "Zonder model kun je gegevens zelf bewerken en opzoeken.",
    },
    toWall: "Naar de muur",
    start: "Beginnen met cureren",
    tryFirst: (count) => `Eerst ${counted(count, works)} proberen`,
  },
  tried: {
    goOnWithAll: (count) => `Verder met alle ${number(count)} werken`,
    goOn: "Verdergaan",
    change: "Setup aanpassen",
  },
};

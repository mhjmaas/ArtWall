import { dutch } from "@/lib/language/writing";
import type { Engine } from "./api";
import type { en } from "./en";

const { dayAndMonth, number } = dutch;

const times = (count: number) => `${number(count)} keer`;

const services: Record<Engine, string> = {
  tavily: "Tavily",
  searxng: "je SearXNG",
};

export const nl: typeof en = {
  title: "Zoeken op het web",
  use: "Zoeken op het web gebruiken",
  add: "Zoeken op het web toevoegen",
  notLoaded: (why) => `Zoeken op het web kon niet worden geladen. ${why}`,
  notSwitched: (why) =>
    `Zoeken op het web kon niet worden aan- of uitgezet. ${why}`,
  note: (engine) =>
    engine
      ? `Met ${services[engine]}, alleen voor de Curator`
      : "Voor werken die geen bron heeft",
  noteInSetup: (engine) =>
    engine
      ? `Voor werken die geen bron heeft. Gebruikt ${services[engine]}`
      : "Voor werken die geen bron heeft, zoals schetsen. Uit tot je het toevoegt",
  about:
    "Alleen voor de Curator, en uit tot je het instelt. Als geen van je bronnen een werk heeft, zoekt de Curator op het web, leest de gevonden pagina’s en vergelijkt hun afbeeldingen met die van jou. Dat helpt het meest bij schetsen en prenten die geen museum laat zien.",
  connection: {
    choose: "Waarmee er gezocht wordt",
    engines: { tavily: "Tavily", searxng: "Je eigen SearXNG" },
    signUp:
      "Maak een account bij Tavily, dat is gratis en zonder creditcard, en kopieer je API-sleutel.",
    getKey: (unseen) => (
      <>
        Sleutel ophalen
        {unseen(", opent in een nieuw tabblad")}
      </>
    ),
    paste: "Plak hem hier.",
    aboutSearxng:
      "SearXNG is een zoekmachine die je zelf draait. Het kost niets en heeft geen sleutel nodig.",
    credential: { tavily: "API-sleutel", searxng: "Adres" },
    keyStored: "Er is een sleutel opgeslagen",
    remove: {
      tavily: "Opgeslagen sleutel verwijderen",
      searxng: "Opgeslagen adres verwijderen",
    },
    notRemoved: (why) => `Verwijderen is niet gelukt. ${why}`,
    sends: {
      tavily:
        "Woorden zoals de kunstenaar en de titel gaan naar Tavily. Je afbeeldingen nooit.",
      searxng:
        "Woorden zoals de kunstenaar en de titel gaan naar de zoekmachines die je SearXNG gebruikt. Je afbeeldingen nooit.",
    },
  },
  state: {
    none: {
      tavily: {
        title: "Nog geen sleutel",
        more: "Artwall controleert hem zodra hij hier staat. Hij blijft op je Artwall-server.",
      },
      searxng: {
        title: "Nog geen adres",
        more: "Artwall probeert het zodra het hier staat.",
      },
    },
    checking: {
      tavily: {
        title: "Je sleutel wordt gecontroleerd…",
        more: "Dit kost geen zoekopdrachten.",
      },
      searxng: {
        title: "Het adres wordt geprobeerd…",
        more: "Artwall kijkt of SearXNG daar is.",
      },
    },
    refused: {
      title: "Tavily accepteert deze sleutel niet",
      more: "Kopieer hem opnieuw. Hij begint met tvly-.",
    },
    notJson: {
      title: "SearXNG antwoordt, maar niet in een vorm die Artwall kan lezen",
      more: "Voeg json toe bij formats in settings.yml, en start SearXNG dan opnieuw.",
    },
    nothingThere: {
      title: "Op dit adres geeft niets antwoord",
      more: "Controleer het, en kijk of SearXNG aan staat.",
    },
    notChecked: {
      tavily: "De sleutel is nog niet gecontroleerd",
      searxng: "Het adres is nog niet gecontroleerd",
    },
    works: { tavily: "Je sleutel werkt", searxng: "Je SearXNG antwoordt" },
    limits: ({ per_work, per_month }) =>
      per_month === null
        ? `Als geen bron een werk heeft, mag de Curator er ${times(per_work)} naar zoeken.`
        : `Als geen bron een werk heeft, mag de Curator er ${times(per_work)} naar zoeken, en ${times(per_month)} per maand.`,
  },
  limits: {
    title: "Hoeveel er gezocht mag worden",
    perWork: "Zoekopdrachten voor één werk",
    perMonth: "Zoekopdrachten per maand",
    none: "Geen grens",
    used: ({ used_this_month: used, starts_again: day }) =>
      `${number(used)} deze maand gebruikt, geteld door Artwall. Op ${dayAndMonth(day)} begint het opnieuw.`,
    free: {
      tavily: "Tavily geeft er 1.000 per maand gratis.",
      searxng:
        "Je eigen SearXNG heeft geen grens. De zoekmachines erachter wel, dus Artwall laat een paar seconden tussen de zoekopdrachten.",
    },
  },
  test: {
    title: "Probeer het",
    words: "Woorden om naar te zoeken",
    run: "Zoeken testen",
    running: "Testen…",
    counts: "Een test telt als één zoekopdracht.",
    credentialFirst: {
      tavily: "Vul eerst je sleutel in.",
      searxng: "Vul eerst een adres in.",
    },
    failed: (why) => `De test kon niet worden uitgevoerd. ${why}`,
  },
};

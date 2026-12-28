import { dutch } from "@/lib/language/writing";
import type { en } from "./en";

const { counted, number, plural } = dutch;

const works = { one: "werk", other: "werken" };
const ENTER = "Vul het adres in. Artwall zoekt dan of je Frame daar is.";

type AboutWorks = Parameters<(typeof en)["removal"]["about"]>[0];

function aboutWorks({ count, isUnreachable, someStay }: AboutWorks): string {
  if (count === 0) {
    return "Er staat niets op wat Artwall stuurde.";
  }
  if (isUnreachable) {
    const stay = plural(count, {
      one: "1 werk dat Artwall stuurde, blijft erop staan",
      other: `${counted(count, works)} die Artwall stuurde, blijven erop staan`,
    });
    return `De tv is niet bereikbaar, dus ${stay}.`;
  }
  const there = `Er ${plural(count, { one: "staat", other: "staan" })} nog ${counted(count, works)} op van Artwall.`;
  return someStay
    ? `${there} Wat nu op het scherm staat, en favorieten op de tv, blijven in elk geval.`
    : there;
}

export const nl: typeof en = {
  part: {
    name: "Je Frames",
    notConnected: "Niet verbonden",
    several: (favorite, others) => `${favorite} en nog ${number(others)}`,
    first: {
      title: "Je Frame",
      hint: "Een Samsung The Frame uit 2020 of later, op hetzelfde netwerk als Artwall.",
    },
    all: {
      title: "Je Frames",
      hint: "Je kunst gaat rechtstreeks naar deze tv’s, over je eigen netwerk.",
    },
  },
  notLoaded: (why) => `Je Frames konden niet worden geladen. ${why}`,
  private: "Je kunst gaat alleen naar deze tv, over je eigen netwerk.",
  address: {
    label: "Adres van de tv",
    help: "Open op de tv de instellingen en dan de netwerkstatus. Het adres staat bij de IP-instellingen.",
  },
  name: {
    label: "Hoe noem je hem?",
    said: (name) => `Artwall zegt dan “Nu op ${name}”.`,
  },
  screen: {
    asks: "Je tv vraagt of Artwall mag verbinden. Toestaan is gekozen.",
    shows: (title) => `Nu op je Frame: ${title}`,
    dark: "Je Frame, nog donker",
    question: "Mag Artwall verbinden?",
    allow: "Toestaan",
    deny: "Weigeren",
    ready: "Klaar voor je kunst",
  },
  tiles: {
    label: "Je Frames",
    question: "Artwall toestaan?",
    new: "Nieuwe Frame",
    notConnected: "Nog niet verbonden",
    add: "Frame toevoegen",
    doNotAdd: "Niet toevoegen",
  },
  link: {
    askAgain: "Opnieuw vragen",
    connect: "Verbinden",
    stop: "Stoppen",
    at: (address) => `Op ${address}.`,
    looking: "Je Frame wordt gezocht…",
    connected: "Verbonden",
    moved: "Dit is dezelfde tv, op het nieuwe adres.",
    asleep: {
      title: "Deze Frame slaapt",
      more: "Zet de tv aan met de afstandsbediening, en probeer het opnieuw.",
    },
    silent: {
      title: "Deze Frame geeft geen antwoord",
      more: "Misschien staat de tv uit. Staat hij aan, dan is het adres misschien veranderd: zoek het op de tv op, en vul het hierboven in.",
    },
    forgotten: {
      title: "Deze Frame laat Artwall niet meer toe",
      more: "Vraag het opnieuw, en kies Toestaan met de afstandsbediening.",
    },
    none: { title: "Nog niet verbonden", more: ENTER },
    another: { title: "Een ander adres", more: ENTER },
    found: (name) => `${name} gevonden`,
    foundNew:
      "Pak de afstandsbediening. De tv gaat vragen of Artwall mag verbinden.",
    foundOther: (frame) =>
      `Dit is een andere tv dan ${frame}. Verbind deze tv, dan wordt het een eigen Frame.`,
    asking: {
      title: "Kijk op je tv",
      more: "Kies Toestaan met de afstandsbediening. De vraag verdwijnt na een tijdje vanzelf.",
    },
  },
  trial: {
    offer: {
      title: "Probeer het",
      more: "Toont een van je werken. De tv gaat daarvoor naar Art Mode.",
    },
    show: "Werk tonen",
    showing: {
      title: "Een van je werken wordt gestuurd…",
      more: "Dit duurt een paar seconden.",
    },
    shown: (title) => ({
      title: `${title} staat er nu op`,
      more: "Haal het weg, dan toont de tv weer wat er eerst was.",
    }),
    takeOff: "Weghalen",
    problem: (title, advice) => `${title}. ${advice}`,
  },
  favorite: {
    is: "Dit is je favoriet",
    isNote: "Artwall stuurt hierheen, tot je een andere Frame kiest.",
    isNot: "Eerst hierheen sturen",
    isNotNote: (favorite) => `Artwall stuurt nu naar ${favorite}.`,
    choose: "Favoriet maken",
  },
  keep: {
    label: "Werken die op de tv blijven",
    note: "Artwall verwijdert de oudste die het zelf stuurde, en verder niets op de tv.",
    last: (count) => `Laatste ${number(count)}`,
    all: "Alle",
  },
  removal: {
    start: (frame) => `${frame} verwijderen`,
    title: (frame) => `${frame} verwijderen?`,
    about: (works, nextFavorite) =>
      [
        aboutWorks(works),
        nextFavorite && `${nextFavorite} wordt je favoriet.`,
      ]
        .filter(Boolean)
        .join(" "),
    deleting: "De werken worden verwijderd…",
    remove: "Verwijderen",
    keepWorks: "Verwijderen, werken bewaren",
    withWorks: (count) =>
      plural(count, {
        one: "Verwijderen met 1 werk",
        other: `Verwijderen met ${number(count)} werken`,
      }),
    failed: (title, advice) => `Verwijderen is niet gelukt. ${title}. ${advice}`,
  },
};

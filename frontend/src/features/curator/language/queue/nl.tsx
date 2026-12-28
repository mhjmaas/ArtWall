import { dutch } from "@/lib/language/writing";
import { roughTime, type RoughTime } from "@/features/curator/queueTime";
import type { en } from "./en";

const { clockTime, counted, dayAndMonth, number } = dutch;

const works = (count: number) =>
  counted(count, { one: "werk", other: "werken" });
const worksOfArt = (count: number) =>
  counted(count, { one: "kunstwerk", other: "kunstwerken" });

const UNITS: Record<RoughTime["unit"], { one: string; other: string }> = {
  minute: { one: "minuut", other: "minuten" },
  // Dutch has no plural for hours that pass.
  hour: { one: "uur", other: "uur" },
  day: { one: "dag", other: "dagen" },
};

function about(seconds: number): string {
  const { count, unit } = roughTime(seconds);
  return count === 1
    ? "ongeveer een minuut"
    : `ongeveer ${counted(count, UNITS[unit])}`;
}

const left = (seconds: number) =>
  seconds < 60 ? "minder dan een minuut" : about(seconds);

export const nl: typeof en = {
  headings: {
    "no-model": "De Curator heeft nog geen model",
    "not-started": "De Curator is nog niet begonnen",
    working: "De Curator is bezig",
    pausing: "De Curator pauzeert zo",
    paused: "De Curator is gepauzeerd",
    lost: "Het model geeft geen antwoord",
    done: "Alles is gecureerd",
  },
  more: {
    working: (seconds, eachWork) =>
      `Nog ${left(seconds)}, met ${counted(eachWork, { one: "seconde", other: "seconden" })} per werk`,
    workingOut: "Na de eerste werken zie je hoelang het nog duurt.",
    pausing: "De werken waar de Curator mee bezig is, komen nog af.",
    paused: "De Curator gaat straks verder waar die stopte.",
    lost: "Artwall probeert het elke minuut opnieuw. De wachtrij blijft bewaard en er wordt niets overgeslagen.",
    done: "Nieuwe kunst komt vanzelf in de wachtrij.",
    notStarted: (count) =>
      `De Curator werkt ${worksOfArt(count)} af op de achtergrond, map voor map.`,
  },
  notDone: (why) => `Dat kon de Curator niet doen. ${why}`,
  page: {
    notLoaded: "De Curator kon niet worden geladen",
    noModel: {
      title: "De Curator heeft nog geen model",
      text: "Al het andere in Artwall werkt ook zonder. Verbind een model, en de Curator zoekt uit wat je kunst is, vindt de stijl en verdeelt alles over je collecties.",
      connect: "Model verbinden",
    },
    newArt: "Nieuwe kunst wordt gecureerd zodra je die toevoegt.",
    meanwhile: "Je kunt de muur intussen gebruiken.",
    model: "Model van de Curator",
    curateAgain: "Opnieuw cureren",
  },
  actions: {
    start: "Beginnen met cureren",
    pause: "Pauzeren",
    continue: "Verdergaan",
    tryAgainNow: "Nu opnieuw proberen",
  },
  now: {
    name: "Waar de Curator naar kijkt",
    lookingAt: (minutes) => {
      if (minutes < 1) {
        return "Nu aan de beurt";
      }
      return minutes === 1
        ? "Nu aan de beurt, al een minuut"
        : `Nu aan de beurt, al ${number(minutes)} minuten`;
    },
    last: "Laatste werk",
    next: "Hierna",
    stoppedAt: "Gestopt bij",
    others: (count) => `en nog ${number(count)} tegelijk`,
    alsoAtWork: "Ook bezig",
    steps: "Laatste stappen",
    starting: "Begint",
    thinking: "Denkt na over de volgende stap",
    compared: (done, of) =>
      `${number(done)} van ${number(of)} afbeeldingen vergeleken`,
    pictures: (done, of) => `${number(done)} van ${number(of)} afbeeldingen.`,
    whyPictures:
      "Bij het zoeken kwam geen duidelijke match naar voren, dus de Curator zoekt naar de afbeelding zelf. Dat kan een paar minuten duren.",
  },
  progress: {
    name: "Hoe ver de Curator is",
    share: (percent) => `${number(percent)} procent klaar`,
    done: (done, of, small) => (
      <>
        {number(done)} {small(`van ${number(of)} werken`)}
      </>
    ),
    doneOf: (done, of) => `${number(done)} van ${works(of)}`,
    wikiArt: {
      who: (count) =>
        `${works(count)} ${count === 1 ? "wacht" : "wachten"} op WikiArt.`,
      why: (perHour, againAt, others) => {
        const waits = `WikiArt antwoordt ${number(perHour)} keer per uur, en Artwall probeert het om ${clockTime(againAt)} opnieuw.`;
        return others
          ? `${waits} De Curator doet intussen andere werken.`
          : waits;
      },
    },
    web: {
      spent: "De zoekopdrachten op het web zijn op voor deze maand.",
      until: (day) =>
        `De Curator gaat tot ${dayAndMonth(day)} zonder verder. Bij Bronnen voor gegevens kun je er meer toestaan.`,
    },
    everythingAgain: "Alles opnieuw cureren",
    justDone: "Net klaar",
    curated: "Gecureerd",
    unmatched: (notes) =>
      notes ? `Geen match gevonden: ${notes}` : "Geen match gevonden",
  },
  menu: {
    noModel: "Nog geen model verbonden",
    notStarted: "Nog niet begonnen",
    working: (seconds) =>
      seconds === null ? "Bezig" : `Bezig, nog ${left(seconds)}`,
    pausing: "Pauzeert na de werken van nu",
    paused: "Gepauzeerd",
    done: (model) => `Helemaal bij, met ${model}`,
  },
  chip: {
    curating: (percent) => `Cureren, ${number(percent)}%`,
    paused: "Curator gepauzeerd",
    stopped: "Curator gestopt",
    open: "De Curator openen",
  },
  again: {
    name: "Werken cureren",
    these: (count) =>
      count === 1 ? "Dit werk cureren" : `Deze ${works(count)} cureren`,
    all: (art) =>
      art === 1 ? "Het enige kunstwerk cureren" : `Alle ${worksOfArt(art)} cureren`,
    notCounted: (why) => `De werken konden niet worden geteld. ${why}`,
    notAdded: (why) => `De werken konden niet worden toegevoegd. ${why}`,
    whatToLookAt: "Waar moet de Curator naar kijken?",
    partsName: "Waarnaar",
    parts: {
      details: {
        name: "Gegevens uit je bronnen",
        detail: "Titel, kunstenaar, jaar en beschrijving",
      },
      style: { name: "Stijl" },
      tags: { name: "Tags" },
      collections: { name: "Collecties" },
    },
    how: "Hoe",
    onlyMissing: "Alleen wat ontbreekt",
    everything: "Alles opnieuw",
    checked: {
      name: "Ook werken die ik heb nagekeken",
      included: "Wat je daar zelf invulde, blijft staan.",
      leftOut: (count) =>
        count === 1 ? "1 werk doet niet mee." : `${works(count)} doen niet mee.`,
    },
    stays:
      "Alleen kunst wordt gecureerd. Wat je zelf invulde, verandert nooit, en een werk houdt zijn gegevens als er niets beters is.",
    chooseParts: "Kies waar de Curator naar moet kijken.",
    noArt: "Hier is geen kunst om te cureren.",
    looksAgain: (art) =>
      `De Curator bekijkt ${worksOfArt(art)} opnieuw. Alleen wat uit je bestanden, je bronnen of van de Curator komt, kan veranderen, en alleen in iets beters.`,
    fillsIn: (art) =>
      `De Curator vult aan wat ontbreekt in ${worksOfArt(art)}.`,
    add: "In de wachtrij zetten",
  },
  newArt: {
    ask: (count) => `Nog ${works(count)} cureren?`,
    why: "De Curator heeft ze nog niet bekeken.",
    notAdded: (why) => `Ze konden niet worden toegevoegd. ${why}`,
    curate: "Cureren",
    notNow: "Niet nu",
  },
  trying: {
    works: "De werken om te proberen",
    done: (done, of, small) => (
      <>
        {number(done)} {small(`van ${works(of)} klaar`)}
      </>
    ),
    work: {
      now: (title) => `${title}, nu bezig`,
      waiting: (title) => `${title}, wacht`,
      done: (title) => `${title}, klaar`,
    },
    curated: (style) => (style ? `Gecureerd. Stijl: ${style}` : "Gecureerd"),
    lost: "Artwall probeert het elke minuut opnieuw. De wachtrij blijft bewaard en er wordt niets overgeslagen. Kijk of de computer met het model aan staat.",
    noModel: "Pas de setup aan om er een te verbinden.",
  },
};

import type { ReactNode } from "react";
import { dutch } from "@/lib/language/writing";
import type { TestLineId } from "@/features/curator/api";
import type { en } from "./en";

const { counted, dayAndTime, decimal, languageName, number } = dutch;

const lines: Record<TestLineId, string> = {
  answers: "Het antwoordt",
  tools: "Het kan dingen opzoeken en gegevens opslaan",
  long: "Het kan lange taken volgen",
  pictures: "Het kan afbeeldingen zien",
  steps: "Het kan meer stappen tegelijk doen",
};

type Shown = (words: string) => ReactNode;

const testLine = (
  name: string,
  passed: boolean | null,
  note: string | null,
  hidden: Shown,
  small: Shown,
): ReactNode => (
  <>
    {passed !== null && <>{hidden(passed ? "Gelukt:" : "Niet gelukt:")} </>}
    {name}
    {note && <> {small(note)}</>}
  </>
);

export const nl: typeof en = {
  model: {
    name: "Model van de Curator",
    title: "Het model van de Curator",
    hint: "Op een eigen computer of bij een online dienst. Het moet werken met het OpenAI-formaat.",
    notConnected: "Niet verbonden",
    notLoaded: (why) =>
      `Het model van de Curator kon niet worden geladen. ${why}`,
    notSaved: (why) => `De wijziging kon niet worden opgeslagen. ${why}`,
    notRemoved: (why) => `Het model kon niet worden verwijderd. ${why}`,
    fields: {
      address: "Adres",
      key: "API-sleutel, als die nodig is",
      keyStored: "Er is een sleutel opgeslagen",
      noKey: "Geen sleutel nodig",
      model: "Model",
      modelName: "Naam van het model",
    },
    removeKey: "De opgeslagen sleutel verwijderen",
    gone: "Het adres heeft dit model niet meer. Kies een ander.",
    choice: {
      none: "Eerst verbinden",
      busy: "Zoekt modellen…",
      connected: "Kies een model",
      trouble: "Eerst verbinden",
    },
    pictures: {
      name: "Laat afbeeldingen zien aan de Curator",
      hint: "Beter in stijlen en tags, en in het onderscheiden van werken die op elkaar lijken. Er gaat een kleine kopie mee.",
    },
    atOnce: {
      name: "Werken tegelijk",
      hint: "Meer gaat sneller, en vraagt meer van de computer met het model.",
    },
    sent: (pictures) =>
      pictures
        ? "Namen, mappen en afbeeldingen van je kunst gaan alleen naar dit adres. Titels en kunstenaars gaan ook naar je bronnen."
        : "Namen en mappen van je kunst gaan alleen naar dit adres. Titels en kunstenaars gaan ook naar je bronnen.",
    remove: "Het model verwijderen",
  },
  link: {
    none: {
      title: "Nog niet verbonden",
      more: "Vul het adres in, en de sleutel als die nodig is. Artwall zoekt dan de modellen op.",
    },
    busy: (host) => ({
      title: `Verbinden met ${host}…`,
      more: "Artwall zoekt op welke modellen er zijn.",
    }),
    connected: {
      title: "Verbonden",
      models: (count) =>
        count === 1 ? "Er is 1 model." : `Er zijn ${number(count)} modellen.`,
      noList: "Het adres zegt niet welke modellen er zijn, dus typ de naam.",
    },
    notLookedUp: "De modellen konden niet worden opgezocht",
  },
  test: {
    run: "Model testen",
    running: "Het model wordt getest…",
    about:
      "Artwall probeert een paar korte vragen en een lange, met verzonnen voorbeelden. Bij een groot model kan dat een paar minuten duren.",
    notRun: (why) => `De test kon niet worden gedaan. ${why}`,
    notChosen: (why) => why,
    ready: "Dit model kan aan het werk",
    notReady: "Met dit model redt de Curator het waarschijnlijk niet",
    line: ({ id, passed }, note, hidden, small) =>
      testLine(lines[id], passed, note, hidden, small),
    writes: ({ language, passed }, note, hidden, small) =>
      testLine(
        `Het kan ${languageName(language)} schrijven`,
        passed,
        note,
        hidden,
        small,
      ),
    notTriedIn: (language) =>
      `Nog niet geprobeerd in het ${languageName(language)}.`,
    onlyYouCanTell: "Alleen jij kunt zien of dit goed leest.",
    usedAnyway:
      "Je koos ervoor om het toch te gebruiken. Deze melding verdwijnt zodra een test lukt.",
    canUseAnyway:
      "Je kunt het toch gebruiken. De Curator stopt dan misschien terwijl veel werken nog niet af zijn.",
    useAnyway: "Toch gebruiken",
    whyNot: {
      noConnection: "Er is nog geen verbinding.",
      noAddress: "Vul eerst een adres in.",
      connecting: "Wacht op de verbinding.",
      otherModel: "Kies eerst een ander model.",
      noName: "Typ eerst de naam van het model.",
      noModel: "Kies eerst een model.",
    },
  },
  log: {
    name: "Logboek van de Curator",
    title: "Logboek van de Curator",
    hint: "Alles wat de Curator en het model zeiden en deden, stap voor stap. Het blijft op deze computer.",
    on: "Aan, de laatste 100 taken",
    off: "Uit",
    notLoaded: (why) =>
      `Het logboek van de Curator kon niet worden geladen. ${why}`,
    keep: "Uitgebreid logboek van de laatste 100 taken bijhouden",
    keepIt: "Uitgebreid logboek bijhouden",
    whenOn: "Als je het uitzet, verdwijnt wat erin staat.",
    whenOff: "Uit. Zet het aan om te zien waarom de Curator iets deed.",
    empty: "Nog geen taken. Hier zie je wat de Curator hierna doet.",
    tasks: "Taken",
    task: (startedAt, result, seconds) => {
      const whole = Math.round(seconds);
      const took =
        whole < 1
          ? "minder dan een seconde"
          : counted(whole, { one: "seconde", other: "seconden" });
      return `${dayAndTime(startedAt)}, ${result}, ${took}`;
    },
    taskNotLoaded: (why) => `Deze taak kon niet worden geladen. ${why}`,
    entries: "Wat er gebeurde",
    seconds: (seconds) => `${decimal(seconds)} s`,
  },
};

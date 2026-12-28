import { dutch } from "@/lib/language/writing";
import type { en } from "./en";

const { ago, number } = dutch;

export const nl: typeof en = {
  picture: "Je afbeelding",
  details: "Gegevens",
  step: (step) => `Stap ${step} van 2`,
  wayOut: {
    toWall: "Terug naar de muur",
    wall: "Muur",
    toFirstSetup: "Terug naar de setup",
  },
  back: "Terug",
  next: "Volgende",
  add: "Toevoegen",
  addAnother: "Nog een afbeelding toevoegen",
  chooseAnother: "Een andere kiezen",
  openWork: "Werk openen",
  keepEditing: "Verder bewerken",
  edit: "Bewerken",
  notAdded: "Nog niet toegevoegd.",
  noAnswerYet: "Nog geen antwoord.",
  noAnswer:
    "Artwall geeft geen antwoord. Kijk of Artwall aan staat en of dit apparaat op je netwerk zit.",
  choosing: {
    action: "Afbeelding kiezen",
    text: "Kies de afbeelding die je wilt toevoegen.",
  },
  arriving: {
    sending: "Je afbeelding wordt verstuurd",
    sent: (percent, seen) => (
      <>Je afbeelding wordt verstuurd{seen(`, ${percent}%`)}</>
    ),
    tryingAgain: "Artwall geeft geen antwoord. Er wordt opnieuw geprobeerd…",
    tryingAgainShort: "Geen antwoord. Opnieuw proberen…",
    makingPreview: "Er wordt een voorbeeld gemaakt…",
    needsPreview:
      "Deze browser kan dit bestand niet tonen, dus Artwall maakt er eerst een voorbeeld van.",
    tiffNeedsPreview:
      "Deze browser kan geen TIFF tonen, dus Artwall maakt er eerst een voorbeeld van.",
    gettingReady: "Je afbeelding wordt klaargezet…",
  },
  whole: {
    withMat:
      "Er valt niets weg. Op de Frame begint de afbeelding met een passe-partout.",
    fits: "De afbeelding past op de Frame, dus een passe-partout is niet nodig.",
    onBlack:
      "Er valt niets weg. Je Frame heeft geen passe-partouts, dus de rest van het scherm blijft zwart.",
    soft: (width, height) =>
      `De afbeelding heeft ${number(width)} × ${number(height)} pixels, en de Frame toont er 3.840 × 2.160. Daar kan het wat onscherp zijn.`,
  },
  savedAs: {
    title: "Opgeslagen als",
    whole: (width, height) =>
      `Je eigen bestand, onveranderd, met ${number(width)} × ${number(height)} pixels.`,
    crop: (width, height) =>
      `Een nieuwe JPEG van ${number(width)} × ${number(height)} pixels.`,
    leavesOut: {
      date: "De datum van de foto gaat niet mee.",
      place: "De plaats van de foto gaat niet mee.",
      both: "De datum en de plaats van de foto gaan niet mee.",
    },
    numbered:
      "Een andere afbeelding in deze map heet al zo, dus deze krijgt een nummer.",
  },
  kind: {
    missing:
      "Kies wat deze afbeelding is. De map is nog door niemand gemarkeerd.",
    unmarked:
      "Deze map is nog door niemand gemarkeerd, dus zeg wat deze afbeelding is.",
    ownOnly: "Dit geldt alleen voor deze afbeelding. De map blijft ongemarkeerd.",
    leftAlone: "Het is geen kunst, dus de Curator doet er niets mee.",
    earlier: {
      "ai-image": "Een AI-afbeelding, vanwege de map waar het eerst in zat.",
      other: "Geen kunst, vanwege de map waar het eerst in zat.",
    },
    curatorLeaves: "De Curator doet er niets mee.",
  },
  problem: {
    failed: "Er ging iets mis in Artwall. Misschien staat er meer in het logboek.",
    notArrived: "De afbeelding is niet aangekomen",
    notArrivedWithoutAnswer:
      "De afbeelding is niet aangekomen, omdat Artwall geen antwoord geeft. Kijk of Artwall aan staat en of dit apparaat op je netwerk zit.",
    heldBack: (megabytes) =>
      `Iets tussen deze browser en Artwall, zoals een proxy, laat een bestand van ${number(megabytes)} MB niet door. Sta daar grotere bestanden toe, of kies een kleiner bestand.`,
    sentAway: {
      title: "Artwall heeft deze afbeelding niet meer",
      advice: "Kies de afbeelding opnieuw. Wat je invulde, staat er nog.",
    },
    maybeSaved:
      "De verbinding viel weg voordat Artwall kon antwoorden, dus misschien hangt de afbeelding al aan je muur. Probeer het opnieuw: Artwall voegt nooit iets dubbel toe.",
    turnedSince:
      "Deze afbeelding lag op zijn kant toen je die bijsneed. Ga terug en snijd de afbeelding opnieuw bij.",
  },
  leaving: {
    title: "Weggaan zonder toe te voegen?",
    crop: "Je uitsnede wordt niet bewaard.",
    details: "Wat je invulde, wordt niet bewaard.",
    onItsWay: "De afbeelding is nog niet aangekomen.",
    stay: "Blijven",
    leave: "Weggaan",
  },
  goingOn: {
    title: "Hiermee verdergaan?",
    chosen: (passed) =>
      passed
        ? `Je koos deze afbeelding ${ago(...passed)}.`
        : "Je hebt deze afbeelding net gekozen.",
    goOn: "Verdergaan",
    drop: "Niet gebruiken",
  },
  readOnly: {
    title: "Artwall kan je kunstmap alleen lezen",
    text: "Artwall kan pas afbeeldingen toevoegen als het daar ook mag schrijven.",
    allow:
      "Geef de gebruiker die Artwall uitvoert toestemming om in de map te schrijven.",
    inHomeAssistant: (setting) => (
      <>
        Zet in Home Assistant {setting("Alleen-lezen")} uit voor de opslag met je
        kunst, en start Artwall opnieuw.
      </>
    ),
    inDocker:
      "Haal in Docker ook “read_only” of “readonly” weg bij de kunstmap, en start Artwall opnieuw.",
  },
  dropping: {
    title: "Laat los om dit aan je muur toe te voegen",
    text: "Eén afbeelding tegelijk: JPEG, PNG, WebP, TIFF, GIF of BMP.",
    several: "Artwall voegt één afbeelding tegelijk toe. Sleep er maar één.",
  },
  added: {
    already: "Dit was al toegevoegd",
    beforeLostAnswer: "Net voordat de verbinding wegviel.",
    returned: (folder) =>
      `Het is terug, in ${folder ? `“${folder}”` : "je kunstmap"}`,
    to: (folder) =>
      `Toegevoegd aan ${folder ? `“${folder}”` : "je kunstmap"}`,
    waits: "De Curator bekijkt het binnenkort.",
  },
};

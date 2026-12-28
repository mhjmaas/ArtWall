import type { WordsOf } from "@/lib/language/codes/list";
import { dutch } from "@/lib/language/writing";

const { number, titled } = dutch;

export const sending: WordsOf<"sending"> = {
  "practice-sent":
    "Het proefsturen is klaar. Er ging niets naar een tv, want er is nog geen Frame verbonden.",
  "now-on-frame": ({ frame }) => `Nu op ${frame}.`,
  "mat-not-there": "Dit passe-partout bestaat niet.",
  "frame-not-connected": "Deze Frame is niet meer verbonden.",
  "frame-name-missing": "Geef de Frame een naam.",
  "frame-name-too-long": ({ most }) => `Gebruik hoogstens ${number(most)} tekens.`,
  "frame-name-taken": "Een andere Frame heet al zo.",
  "frames-unreadable": ({ file }) =>
    `Je Frames in ${file} konden niet worden gelezen.`,
  "frames-not-stored": "Je Frames konden niet worden opgeslagen.",
  "tv-address-not-accepted": titled({
    title: "Dit is geen adres",
    advice: "Vul een adres in zoals 192.168.1.50.",
  }),
  "nothing-at-address": titled({
    title: "Op dit adres antwoordt niets",
    advice: "Controleer het adres, en kijk of de tv aan staat.",
  }),
  "tv-is-no-frame": titled({
    title: "Deze tv is geen Frame",
    advice: "Artwall kan alleen kunst sturen naar een Samsung The Frame.",
  }),
  "tv-connected-already": ({ frame }) =>
    titled({
      title: "Deze tv heb je al",
      advice: `Je noemt hem ${frame}.`,
    }),
  "other-tv-at-address": ({ frame }) =>
    titled({
      title: "Op dit adres antwoordt een andere tv",
      advice: `${frame} heeft misschien een nieuw adres. Zoek het op de tv op.`,
    }),
  "connecting-denied": titled({
    title: "De tv heeft Artwall geweigerd",
    advice:
      "Vraag het opnieuw, en kies Toestaan. Vraagt de tv het niet meer? Zoek dan in de instellingen van de tv welke apparaten mogen verbinden, en sta Artwall daar toe.",
  }),
  "connecting-unanswered": titled({
    title: "De vraag op de tv is niet beantwoord",
    advice: "Vraag het opnieuw, en kies Toestaan met de afstandsbediening.",
  }),
  "connecting-stopped": "Artwall wacht niet meer op de tv.",
  "frame-refuses-art": titled({
    title: "Naar deze Frame kan Artwall geen kunst sturen",
    advice: "Zet de tv uit en weer aan, en probeer het opnieuw.",
  }),
  "frame-asleep": titled({
    title: "Deze Frame slaapt",
    advice: "Zet de tv aan met de afstandsbediening, en probeer het opnieuw.",
  }),
  "frame-silent": titled({
    title: "Deze Frame geeft geen antwoord",
    advice: "Staat hij aan? Je passe-partout blijft bewaard.",
  }),
  "frame-forgot-artwall": titled({
    title: "Deze Frame laat Artwall niet meer toe",
    advice: "Verbind de Frame opnieuw, en kies Toestaan op de tv.",
  }),
  "frame-refused-work": titled({
    title: "Deze Frame heeft het werk geweigerd",
    advice: "Probeer het opnieuw, of zet de tv eerst uit en weer aan.",
  }),
  "frame-too-slow": titled({
    title: "Deze Frame deed er te lang over",
    advice: "Misschien is de tv nog bezig. Probeer het zo opnieuw.",
  }),
  "work-not-shown": titled({
    title: "Deze Frame toont het werk niet",
    advice:
      "De afbeelding staat op de tv, maar die toont iets anders. Probeer het opnieuw.",
  }),
  "works-not-deleted": titled({
    title: "Deze Frame heeft niet alle werken verwijderd",
    advice: "Probeer het opnieuw, of verwijder de Frame en bewaar de werken.",
  }),
  "work-unreadable": titled({
    title: "Deze afbeelding kon niet worden gelezen",
    advice: "Is de schijf met je kunst aangesloten?",
  }),
  "no-works-to-show": titled({
    title: "Er is nog geen werk om te tonen",
    advice: "Artwall moet eerst je kunst vinden.",
  }),
};

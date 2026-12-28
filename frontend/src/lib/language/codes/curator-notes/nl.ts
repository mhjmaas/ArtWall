import type { WordsOf } from "@/lib/language/codes/list";
import { named, opening } from "@/lib/language/sources/nl";
import { dutch, withFullStop } from "@/lib/language/writing";

const { all, plural } = dutch;

const AGAIN = "Het kan helpen om dit werk opnieuw te cureren.";

/** The names of sources at the start of a sentence. */
const inARow = ([first = "", ...rest]: string[]) => [
  opening(first),
  ...rest.map(named),
];

export const curatorNotes: WordsOf<"curator-notes"> = {
  "match-without-picture": ({ source }) =>
    `Match niet bevestigd: ${named(source)} gaf geen afbeelding om mee te vergelijken.`,
  "match-not-recognized": ({ source }) =>
    `Match niet bevestigd: Artwall herkende je werk niet in de afbeelding van ${named(source)}.`,
  "match-not-compared": ({ source }) =>
    `Match niet bevestigd: Artwall heeft je werk niet vergeleken met de afbeelding van ${named(source)}.`,
  "curator-saw-both-pictures":
    "De Curator bekeek beide afbeeldingen en vond dat het hetzelfde werk is.",
  "curator-saw-not-both-pictures":
    "De Curator heeft niet beide afbeeldingen bekeken.",
  "title-of-one-website": ({ site }) =>
    `Match niet bevestigd: alleen ${site} geeft deze titel.`,
  "earlier-details-not-confirmed":
    "Een afbeelding bevestigde deze match, maar niet de gegevens die van een eerdere match zijn gebleven.",
  "earlier-match-not-confirmed":
    "De eerdere match blijft, en is nog steeds niet bevestigd.",
  "file-calls-it-otherwise": ({ own, other }) =>
    `Het bestand noemt het “${own}”, maar de afbeelding is “${other}”.`,
  "file-title-not-full": ({ own, other }) =>
    `Het bestand noemt het “${own}”. De volledige titel is “${other}”.`,
  "only-artwall-compared":
    "Artwall vergeleek de afbeeldingen, en dat bevestigde het. De Curator heeft ze niet gezien.",
  "curator-disagrees": ({ source, why }) =>
    `Artwall herkende het werk in een afbeelding van ${named(source)}, maar de Curator is het daar niet mee eens: ${withFullStop(why)}`,
  "curator-disagrees-without-reason": ({ source }) =>
    `Artwall herkende het werk in een afbeelding van ${named(source)}, maar de Curator vond geen duidelijke match en gaf geen reden.`,
  "sources-silent": ({ sources }) =>
    `${all(inARow(sources))} ${plural(sources.length, { one: "gaf", other: "gaven" })} geen antwoord. ${AGAIN}`,
  "many-sources-silent": ({ sources }) =>
    `${all([...inARow(sources), "andere bronnen"])} gaven geen antwoord. ${AGAIN}`,
  "web-searches-were-spent":
    "De zoekopdrachten op het web waren op voor deze maand. Het kan helpen om dit werk later opnieuw te cureren.",
  "no-style-fits": ({ why }) => `Geen stijl: ${withFullStop(why)}`,
};

export const curatorGaveUp: WordsOf<"curator-gave-up"> = {
  "gave-up-after-time": "De Curator deed drie keer te lang over dit werk.",
  "gave-up-after-requests":
    "De Curator had drie keer te veel stappen nodig voor dit werk.",
  "gave-up-after-answers":
    "De antwoorden van de Curator over dit werk waren drie keer niet bruikbaar.",
  "gave-up-after-errors": "Er ging drie keer iets mis bij dit werk.",
};

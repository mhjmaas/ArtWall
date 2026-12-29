import type { WordsOf } from "@/lib/language/codes/list";
import { opening } from "@/lib/language/sources/nl";
import { dutch } from "@/lib/language/writing";

const { clockTime, duration, number } = dutch;

const ADDRESSES: Partial<Record<string, string>> = {
  search: "Het zoekadres",
  details: "Het adres voor details",
  picture: "Het adres van de afbeelding",
  list: "Het adres van de lijst",
  page: "Het adres van de pagina",
  article: "Het adres van het artikel",
  "sign-in": "Het adres om in te loggen",
};

const wrong = (address: string, why: string) =>
  `${ADDRESSES[address] ?? "Het adres"} werkte niet: ${why}`;

const itHas = (names: string[]) =>
  names.length > 0 ? ` Dit is er wel: ${names.join(", ")}.` : "";

/** The details that a source can lack, by their names in the settings. */
const DETAILS: Partial<Record<string, string>> = {
  title: "titel",
  artist: "kunstenaar",
  year: "jaar",
  style: "stijl",
  description: "beschrijving",
  picture: "afbeelding",
};

export const lookup: WordsOf<"lookup"> = {
  "source-removed": "Deze bron is verwijderd.",
  "source-built-in": ({ source }) =>
    `${opening(source)} is ingebouwd en blijft dus staan.`,
  "source-name-taken": "Een andere bron heeft deze naam al.",
  "source-switched-off": "Deze bron staat uit.",
  "sources-unreadable": ({ file }) =>
    `De bronnen in ${file} konden niet worden gelezen.`,
  "sources-not-stored": "De bronnen konden niet worden opgeslagen.",
  "contact-unreadable": ({ file }) =>
    `Het contactadres in ${file} kon niet worden gelezen.`,
  "contact-not-stored": "Het contactadres kon niet worden opgeslagen.",
  "result-not-there": "Dit resultaat is er niet meer. Zoek opnieuw.",
  "result-picture-not-there": "Deze afbeelding is er niet.",
  "result-picture-too-large": "De afbeelding is te groot.",
  "result-picture-unreadable": "De afbeelding kon niet worden gelezen.",
  "search-words-missing": "Vul woorden in om naar te zoeken.",
  "email-address-not-accepted":
    "Vul een e-mailadres in, zoals jij@voorbeeld.nl.",
  "number-not-accepted": ({ most }) =>
    `Vul een getal in van 1 tot en met ${number(most)}.`,
  "at-once-not-accepted": ({ most }) =>
    `Kies van 1 tot en met ${number(most)}.`,
  "search-address-missing": "Vul een zoekadres in.",
  "address-not-complete":
    "Vul een volledig adres in, dat met https:// of http:// begint.",
  "address-has-password":
    "Laat de gebruikersnaam en het wachtwoord uit het adres weg.",
  "server-not-in-address":
    "De naam van de server moet in het adres zelf staan.",
  "place-missing": ({ place }) => `Zet ${place} in het adres.`,
  "place-unknown": ({ place }) =>
    `Alleen ${place} en {key} kunnen hier worden ingevuld.`,
  "results-path-not-accepted":
    "Vul een veld in zoals data, of een pad zoals data.items.",
  "title-field-missing": "Vul het veld in waar de titel in staat.",
  "field-not-accepted":
    "Vul een veld in zoals title, of een pad zoals tags[].term.",
  "header-name-not-accepted":
    "Een naam heeft alleen letters, cijfers en -, zonder spaties.",
  "header-is-artwalls": "Deze header zet Artwall er zelf bij. Kies een andere.",
  "header-value-not-accepted": ({ most }) =>
    `Een waarde heeft alleen letters, cijfers, leestekens en spaties, hoogstens ${number(most)}.`,
  "header-name-missing": "Vul ook de naam van de header in.",
  "header-value-missing": "Vul de waarde van de header in.",
  "key-for-other-server":
    "Het adres gaat nu naar een andere server. Vul de sleutel opnieuw in, of verwijder hem.",
  "source-works": ({ title, facts, lacks }) => {
    const first = [title || "Zonder titel", ...facts].join(", ");
    const works = `Het werkt. Eerste resultaat: ${first}.`;
    const missing = lacks.map((detail) => DETAILS[detail] ?? detail);
    return missing.length > 0
      ? `${works} Geen resultaat heeft dit: ${missing.join(", ")}.`
      : works;
  },
  "source-found-nothing": ({ words }) =>
    `Er komt antwoord, maar er is niets gevonden voor “${words}”. Probeer andere woorden.`,
  "source-busy": ({ source, seconds }) =>
    `${opening(source)} heeft het druk. Probeer het over ${duration(seconds)} opnieuw.`,
  "source-spent": ({ source, again_at: time }) =>
    `${opening(source)} is om ${clockTime(time)} weer beschikbaar.`,
  "source-slow": ({ source }) =>
    `${opening(source)} deed te lang over een antwoord.`,
  "source-refuses": ({ source }) =>
    `${opening(source)} weigerde te antwoorden. Probeer het later opnieuw.`,
  "source-unreachable": ({ source }) =>
    `${opening(source)} was niet bereikbaar. Probeer het later opnieuw.`,
  "source-answer-unexpected": ({ source }) =>
    `${opening(source)} gaf een onverwacht antwoord. Probeer het later opnieuw.`,
  "key-place-empty":
    "Het adres heeft een plek voor een API-sleutel. Vul die in.",
  "key-refused": ({ host }) =>
    `De API-sleutel werkte niet: ${host} accepteerde hem niet.`,
  "key-may-be-needed": ({ host }) =>
    `${host} weigerde te antwoorden. Misschien is er een API-sleutel nodig.`,
  "wikiart-keys-missing":
    "WikiArt heeft je gratis sleutels nodig. Vul ze in bij Bronnen voor gegevens.",
  "wikiart-keys-refused":
    "WikiArt accepteert je sleutels niet. Kopieer ze opnieuw bij Bronnen voor gegevens.",
  "wikiart-off-without-keys": "WikiArt heeft eerst je gratis sleutels nodig.",
  "keys-checks-spent": ({ source, again_at: time }) =>
    `${opening(source)} kan om ${clockTime(time)} weer sleutels controleren.`,
  "address-invalid": ({ address }) => wrong(address, "het is geen geldig adres."),
  "address-refuses": ({ address, host }) =>
    wrong(address, `${host} weigerde te antwoorden.`),
  "address-empty": ({ address, host }) =>
    wrong(address, `${host} heeft daar niets.`),
  "address-error": ({ address, host, status }) =>
    wrong(address, `${host} antwoordde met fout ${status}.`),
  "address-slow": ({ address, host }) =>
    wrong(address, `${host} deed te lang over een antwoord.`),
  "address-unreachable": ({ address, host }) =>
    wrong(address, `${host} was niet bereikbaar.`),
  "address-not-json": ({ address, host }) =>
    wrong(address, `${host} antwoordde niet met JSON.`),
  "address-too-much": ({ address, host }) =>
    wrong(address, `${host} stuurde te veel in één keer.`),
  "address-compressed": ({ address, host }) =>
    wrong(
      address,
      `${host} stuurde een gecomprimeerd antwoord, en daar was niet om gevraagd.`,
    ),
  "address-damaged": ({ address, host }) =>
    wrong(
      address,
      `${host} stuurde een gecomprimeerd antwoord dat beschadigd is.`,
    ),
  "address-leads-nowhere": ({ address, host }) =>
    wrong(address, `${host} verwijst naar iets wat geen webadres is.`),
  "address-sends-key-on": ({ address, host }) =>
    wrong(
      address,
      `${host} wil de API-sleutel doorsturen naar een andere server.`,
    ),
  "address-redirects": ({ address, host }) =>
    wrong(address, `${host} verwijst te vaak door.`),
  "address-not-usual": ({ address, host }) =>
    wrong(address, `${host} staat niet op een gewoon adres van een website.`),
  "address-not-public": ({ address, host }) =>
    wrong(address, `${host} verwijst naar een adres dat niet openbaar is.`),
  "details-not-there":
    "Het adres voor details werkte niet: het geeft geen resultaat.",
  "results-not-there": ({ path, names }) =>
    `De lijst met resultaten werkte niet: er is geen lijst bij “${path}”.${itHas(names)}`,
  "results-not-itself": ({ names }) =>
    `De lijst met resultaten werkte niet: het antwoord zelf is geen lijst.${itHas(names)}`,
  "results-without-id": ({ path }) =>
    `De lijst met resultaten werkte niet: de resultaten bij “${path}” hebben geen ID voor het adres voor details.`,
  "results-not-complete": ({ path }) =>
    `De lijst met resultaten werkte niet: de resultaten bij “${path}” zijn niet volledig. Vul een adres voor details in als het ID’s zijn.`,
  "title-not-there": ({ field, names }) =>
    `De velden werkten niet: geen resultaat heeft een titel bij “${field}”.${itHas(names)}`,
  "limits-unknown":
    "Artwall weet niet hoeveel deze bron toestaat, en begint daarom voorzichtig.",
  "limits-of-wikidata":
    "Wikidata staat er 200 per minuut toe als Artwall zegt wie het is.",
  "limits-of-wikipedia":
    "Wikipedia deelt de grens met Wikidata: 200 per minuut voor allebei samen.",
  "limits-of-the-art-institute":
    "Het Art Institute staat er 60 per minuut toe.",
  "limits-of-the-met": "The Met staat er 80 per seconde toe.",
  "limits-of-cleveland":
    "Het Cleveland Museum of Art noemt geen grens, dus Artwall vraagt voorzichtig.",
  "limits-of-the-rijksmuseum":
    "Het Rijksmuseum noemt geen grens, dus Artwall vraagt hoogstens 4 keer per seconde iets.",
  "limits-of-wikiart":
    "WikiArt staat er met gratis sleutels 4 per seconde en 400 per uur toe.",
};

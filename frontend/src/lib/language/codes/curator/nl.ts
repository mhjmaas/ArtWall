import type { WordsOf } from "@/lib/language/codes/list";
import { dutch } from "@/lib/language/writing";

const { all, decimal, languageName, plural, timeLimit, titled } = dutch;

export const curator: WordsOf<"curator"> = {
  "no-model": "Verbind eerst het model van de Curator.",
  "only-art-curated": "Alleen kunst wordt gecureerd.",
  "only-curated-translated":
    "Alleen kunst die de Curator of jij hebt bekeken, kan worden vertaald.",
  "curated-already": "De Curator is al bezig met dit werk.",
  "lists-suggested-already": "De Curator maakt al een voorstel voor lijsten.",
  "model-address-not-accepted":
    "Vul een adres in dat met http:// of https:// begint.",
  "key-in-model-address":
    "Laat de sleutel uit het adres weg, en vul hem hieronder in.",
  "model-name-too-long": "Vul een kortere naam in.",
  "model-key-not-accepted": "Vul de sleutel in zoals je hem hebt gekregen.",
  "model-missed-nothing":
    "Alleen een model dat iets niet haalde in de test, kun je toch gebruiken.",
  "model-not-complete": "Vul eerst een adres en een model in.",
  "model-unreadable": ({ file }) =>
    `Het model van de Curator in ${file} kon niet worden gelezen.`,
  "model-not-stored":
    "Het model van de Curator kon niet worden opgeslagen.",
  "logged-task-gone": "Deze taak staat niet in het logboek.",
  "log-not-changed":
    "Het logboek van de Curator kon niet worden aangepast.",
};

const TOO_SHORT =
  "Misschien staat het programma met het model te korte gesprekken toe.";

export const curatorModel: WordsOf<"curator-model"> = {
  "no-model-server": titled({
    title: "Er komt antwoord, maar niet van een modelserver",
    advice: "Controleer het adres. Het eindigt vaak op /v1.",
  }),
  "model-server-error": titled({
    title: "De modelserver antwoordde met een fout",
  }),
  "model-answer-too-long": titled({ title: "Het antwoord was veel te lang" }),
  "model-silent": ({ seconds }) =>
    titled({ title: `Er kwam geen antwoord binnen ${timeLimit(seconds)}` }),
  "nothing-at-model-address": titled({
    title: "Op dit adres geeft niets antwoord",
    advice: "Controleer het, en kijk of de computer met het model aan staat.",
  }),
  "model-answer-broke-off": titled({
    title: "Het antwoord brak af voordat het compleet was",
  }),
  "model-key-refused": titled({
    title: "Het adres accepteert deze sleutel niet",
    advice: "Controleer hem, of vul een andere in.",
  }),
  "model-key-needed": titled({
    title: "Het adres vraagt om een sleutel",
    advice: "Vul die hierboven in.",
  }),
  "model-not-at-address": titled({
    title: "Het adres heeft geen model met deze naam",
    advice: "Kies een van de modellen die er wel zijn.",
  }),
  "model-answer-unreadable": titled({
    title: "Het antwoord kon niet worden gelezen",
    advice: "Controleer of dit het adres van een modelserver is.",
  }),
  "model-answered": ({ seconds }) => `in ${decimal(seconds)} seconden`,
  "steps-make-faster": "en dat maakt het sneller",
  "tools-not-used":
    "Het gebruikte de hulpmiddelen niet die Artwall het gaf.",
  "long-message-forgotten": `Het begin van een lang bericht ging verloren. ${TOO_SHORT}`,
  "long-message-refused": `Een lang bericht was te lang. ${TOO_SHORT}`,
  "pictures-not-seen":
    "Zonder afbeeldingen werkt de Curator alleen met namen en bronnen.",
  "steps-not-together": "Zonder dit werkt de Curator langzamer.",
  "translation-not-saved": "Er is geen vertaling opgeslagen.",
  "translation-in-another-language": ({ language }) =>
    `In de vertaling staat tekst in het ${languageName(language)}.`,
  "translation-without-years": ({ years }) =>
    `In de vertaling ${plural(years.length, { one: "ontbreekt het jaar", other: "ontbreken de jaren" })} ${all(years.map(String))}.`,
  "not-tried": "Niet geprobeerd, omdat er geen antwoord komt.",
};

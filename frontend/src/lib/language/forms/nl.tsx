import { dutch } from "@/lib/language/writing";
import type { en } from "./en";

const { counted, languageName } = dutch;

export const nl: typeof en = {
  from: "Van:",
  opensInNewTab: (name) => `${name}, opent in een nieuw tabblad`,
  emptied: (language, others) => {
    const where =
      others.length === 1
        ? `In het ${languageName(others[0])}`
        : "In andere talen";
    return `Alleen leeg in het ${languageName(language)}. ${where} blijft de tekst staan.`;
  },
  unsaved: (count, rest) => (
    <>
      {counted(count, { one: "wijziging", other: "wijzigingen" })}
      {rest(", nog niet opgeslagen")}
    </>
  ),
  noChanges: "Geen wijzigingen",
  cancel: "Annuleren",
  saving: "Opslaan…",
  leaving: {
    title: "Weggaan zonder op te slaan?",
    text: (count) =>
      `${counted(count, { one: "wijziging", other: "wijzigingen" })} niet opgeslagen`,
    stay: "Verder bewerken",
    leave: "Niet opslaan",
  },
};

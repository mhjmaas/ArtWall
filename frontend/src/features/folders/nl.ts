import { dutch } from "@/lib/language/writing";
import type { en } from "./en";

const { all, counted, number, plural } = dutch;

export const nl: typeof en = {
  part: {
    name: "Mappen",
    note: "Wat kunst is, en wat niet",
    title: "Wat er in elke map zit",
    hint: "Een map volgt de map eromheen, tot je hem zelf markeert.",
  },
  loading: "De mappen worden geladen…",
  notLoaded: (why) => `De mappen konden niet worden geladen. ${why}`,
  notMarked: (why) => `De markering kon niet worden opgeslagen. ${why}`,
  tryAgain: "Opnieuw proberen",
  list: "Mappen",
  artRoot: (path) => `Alles in ${path}`,
  showFolders: (name) => `Mappen in ${name} tonen`,
  holds: (name) => `Wat er in ${name} zit`,
  pictures: ({ count, own, by_other_folder: byOthers }) =>
    [
      number(count),
      own && `${number(own)} door jou ingesteld`,
      byOthers && `${number(byOthers)} door een andere map ingesteld`,
    ]
      .filter(Boolean)
      .join(", "),
  summary: ({ art, "ai-image": aiImages, other }) => {
    const works = `${counted(art, { one: "kunstwerk", other: "kunstwerken" })} voor de Curator.`;
    const rest = [
      aiImages &&
        counted(aiImages, { one: "AI-afbeelding", other: "AI-afbeeldingen" }),
      other &&
        counted(other, {
          one: "overige afbeelding",
          other: "overige afbeeldingen",
        }),
    ].filter((words) => words !== 0);
    if (rest.length === 0) {
      return works;
    }
    const go = plural(aiImages + other, { one: "gaat", other: "gaan" });
    return `${works} ${all(rest)} ${go} nooit naar een model.`;
  },
};

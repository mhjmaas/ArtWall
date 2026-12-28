import { dutch } from "@/lib/language/writing";
import type { en } from "./en";

const { number, plural } = dutch;

export const nl: typeof en = {
  name: "De kunstenaar, de titel en het jaar uit bestandsnamen lezen",
  reading: "De namen worden gelezen…",
  notLoaded: (why) =>
    `Artwall kon niet nagaan of het bestandsnamen leest. ${why}`,
  notChanged: (why) => `Dit kon niet worden veranderd. ${why}`,
  detail: ({ pictures, named, example, read }) => {
    const have = plural(named, {
      one: "heeft een naam",
      other: "hebben een naam",
    });
    const names = example
      ? `${number(named)} van je ${number(pictures)} afbeeldingen ${have} zoals “${example}”.`
      : "Voor namen zoals “Gustav Klimt - De kus (1908).jpg”. Nog geen van je afbeeldingen heeft er zo een.";
    const wins = `${names} Wat je zelf invult, gaat altijd voor.`;
    return read ? `${wins} Als je dit uitzet, blijft wat er gelezen is.` : wins;
  },
};

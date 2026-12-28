import type { InEveryLanguage } from "@/lib/language/language";
import { en } from "./en";
import { nl } from "./nl";

export type RandomWords = typeof en;
export const messages: InEveryLanguage<RandomWords> = { en, nl };

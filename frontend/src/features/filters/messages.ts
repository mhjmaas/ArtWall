import type { InEveryLanguage } from "@/lib/language/language";
import { en } from "./en";
import { nl } from "./nl";

export type FilterWords = typeof en;
export const messages: InEveryLanguage<FilterWords> = { en, nl };

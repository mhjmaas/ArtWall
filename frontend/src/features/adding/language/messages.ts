import type { InEveryLanguage } from "@/lib/language/language";
import { en } from "./en";
import { nl } from "./nl";

export type AddingWords = typeof en;
export const messages: InEveryLanguage<AddingWords> = { en, nl };

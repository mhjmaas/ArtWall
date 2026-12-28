import type { InEveryLanguage } from "@/lib/language/language";
import { en } from "./en";
import { nl } from "./nl";

export type DetailWords = typeof en;
export const messages: InEveryLanguage<DetailWords> = { en, nl };

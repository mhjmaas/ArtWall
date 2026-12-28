import type { InEveryLanguage } from "@/lib/language/language";
import { en } from "./en";
import { nl } from "./nl";

export type LookupWords = typeof en;
export const messages: InEveryLanguage<LookupWords> = { en, nl };

import type { InEveryLanguage } from "@/lib/language/language";
import { en } from "./en";
import { nl } from "./nl";

export type KnownWords = typeof en;
export const messages: InEveryLanguage<KnownWords> = { en, nl };

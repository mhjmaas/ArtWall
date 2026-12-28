import type { InEveryLanguage } from "@/lib/language/language";
import { en } from "./en";
import { nl } from "./nl";

export type WebSearchWords = typeof en;
export const messages: InEveryLanguage<WebSearchWords> = { en, nl };

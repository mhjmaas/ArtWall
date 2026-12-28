import type { InEveryLanguage } from "@/lib/language/language";
import { en } from "./en";
import { nl } from "./nl";

export type ListWords = typeof en;
export const messages: InEveryLanguage<ListWords> = { en, nl };

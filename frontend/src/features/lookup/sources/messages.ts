import type { InEveryLanguage } from "@/lib/language/language";
import { en } from "./en";
import { nl } from "./nl";

export type SourceWords = typeof en;
export const messages: InEveryLanguage<SourceWords> = { en, nl };

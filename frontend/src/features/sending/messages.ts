import type { InEveryLanguage } from "@/lib/language/language";
import { en } from "./en";
import { nl } from "./nl";

export type SendingWords = typeof en;
export const messages: InEveryLanguage<SendingWords> = { en, nl };

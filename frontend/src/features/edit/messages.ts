import type { InEveryLanguage } from "@/lib/language/language";
import { en } from "./en";
import { nl } from "./nl";

export type EditWords = typeof en;
export const messages: InEveryLanguage<EditWords> = { en, nl };

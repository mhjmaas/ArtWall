import type { InEveryLanguage } from "@/lib/language/language";
import { en } from "./en";
import { nl } from "./nl";

export type FirstSetupWords = typeof en;
export const messages: InEveryLanguage<FirstSetupWords> = { en, nl };

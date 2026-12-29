import type { InEveryLanguage } from "@/lib/language/language";
import { en } from "./en";
import { nl } from "./nl";

export type WallWords = typeof en;
export const messages: InEveryLanguage<WallWords> = { en, nl };

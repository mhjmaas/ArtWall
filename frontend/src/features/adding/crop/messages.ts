import type { InEveryLanguage } from "@/lib/language/language";
import { en } from "./en";
import { nl } from "./nl";

export type CropWords = typeof en;
export const messages: InEveryLanguage<CropWords> = { en, nl };

import type { InEveryLanguage } from "@/lib/language/language";
import { en } from "./en";
import { nl } from "./nl";

export const messages: InEveryLanguage<typeof en> = { en, nl };

/** For modules without React. */
export type CuratingWords = typeof en;

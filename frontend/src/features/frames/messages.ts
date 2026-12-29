import type { InEveryLanguage } from "@/lib/language/language";
import { en } from "./en";
import { nl } from "./nl";

export type FrameWords = typeof en;
export const messages: InEveryLanguage<FrameWords> = { en, nl };

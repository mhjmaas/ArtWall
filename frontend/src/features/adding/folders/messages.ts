import type { InEveryLanguage } from "@/lib/language/language";
import { en } from "./en";
import { nl } from "./nl";

export type FolderWords = typeof en;
export const messages: InEveryLanguage<FolderWords> = { en, nl };

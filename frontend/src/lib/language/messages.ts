/** The messages of the shared parts, and of what the server tells. */

import { en } from "./en";
import type { InEveryLanguage } from "./language";
import { nl } from "./nl";

export type SharedMessages = typeof en;
export const sharedMessages: InEveryLanguage<SharedMessages> = { en, nl };

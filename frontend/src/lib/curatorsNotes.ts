/** The Curator's notes on a work, where there is no room for their two parts. */

import type { ToldCode } from "./language/codes/list";
import type { SharedMessages } from "./language/messages";
import { inPlainWords } from "./told";

/** The Curator's words, and then what Artwall tells below them, as one text. Null when
 * there is neither. */
export function notesInOneText(
  curators: string | null,
  artwalls: ToldCode[],
  shared: SharedMessages,
): string | null {
  const said = artwalls.map((told) => inPlainWords(told, shared));
  return [curators, ...said].filter(Boolean).join(" ") || null;
}

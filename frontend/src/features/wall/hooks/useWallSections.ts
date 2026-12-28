import { useMemo } from "react";
import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";
import { wallSections, type WallSection } from "@/lib/wallSections";
import type { FilterState, WallState } from "@/lib/wallState";

/** What hangs on the wall, one section after another, once its fonts can be measured. */
export function useWallSections(
  { total, sections: loaded }: Pick<WallState, "total" | "sections">,
  filters: FilterState,
  fontsReady: boolean,
): WallSection[] {
  const words = useMessages(sharedMessages);
  // Memoized, because hanging thousands of sections again takes a while.
  return useMemo(() => {
    if (!fontsReady || total === 0 || !loaded) {
      return [];
    }
    const { sections, group, names_in_other_languages: languages } = loaded;
    return wallSections(sections, { filters, group }, words, languages);
  }, [fontsReady, filters, total, loaded, words]);
}

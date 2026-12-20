import type { TabId } from "@/features/filters/components/DrawerTabs";
import type { SortOrder } from "@/lib/sortOrder";
import type { FilterKind } from "./filterChoices";

/** What the drawer shows. It is the same when the drawer opens again. */
export interface DrawerView {
  tab: FilterKind;
  /** The tab that was opened for the words, or null for what matches them. */
  wordsTab: TabId | null;
  order: SortOrder;
  /** The innermost open folder, or null to follow the selected folders. */
  openFolder: string | null;
  /** The option to start the list at, after it was found by its name. */
  startId?: string;
  /** List every filter that is on, and not only those that fit in the field. */
  allFilters: boolean;
}

export const initialDrawerView: DrawerView = {
  tab: "collections",
  wordsTab: null,
  order: "count",
  openFolder: null,
  allFilters: false,
};

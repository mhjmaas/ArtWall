import { useStoredChoice } from "@/hooks/useStoredChoice";
import { isGroup, type Grouping } from "@/lib/wallGroups";

function storedGroup(stored: string | null): Grouping {
  return isGroup(stored) ? stored : "folder";
}

/** What the wall is grouped by on this device: by folder, until chosen otherwise. */
export function useChosenGroup(): [Grouping, (group: Grouping) => void] {
  return useStoredChoice("artwall-group", storedGroup);
}

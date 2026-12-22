import { useStoredChoice } from "@/hooks/useStoredChoice";
import { isRows, type Rows } from "@/lib/hangGroups";

function storedRows(stored: string | null): Rows | null {
  const rows = Number(stored);
  return isRows(rows) ? rows : null;
}

/** The number of rows chosen on this device, or null to follow the window. */
export function useChosenRows(): [Rows | null, (rows: Rows) => void] {
  return useStoredChoice("artwall-rows", storedRows);
}

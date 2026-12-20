import { useState } from "react";
import { isRows, type Rows } from "@/lib/hangGroups";

const STORAGE_KEY = "artwall-rows";

// Reading or writing storage fails where a browser blocks it.
function storedRows(): Rows | null {
  try {
    const stored = Number(window.localStorage.getItem(STORAGE_KEY));
    return isRows(stored) ? stored : null;
  } catch {
    return null;
  }
}

/** The number of rows chosen on this device, or null to follow the window. */
export function useChosenRows(): [Rows | null, (rows: Rows) => void] {
  const [rows, setRows] = useState(storedRows);
  const chooseRows = (chosen: Rows) => {
    setRows(chosen);
    try {
      window.localStorage.setItem(STORAGE_KEY, String(chosen));
    } catch {
      // The choice then lasts until the page is closed.
    }
  };
  return [rows, chooseRows];
}

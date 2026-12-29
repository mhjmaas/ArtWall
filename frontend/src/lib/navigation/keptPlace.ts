/**
 * The place on the wall, kept in this browser for the next visit. The browser's
 * history has it too, but only for as long as the tab is there, and Home Assistant
 * makes the frame around Artwall anew each time it is opened.
 */

import { isRecord } from "@/lib/guards";
import type { Grouping } from "@/lib/wallGroups";
import { initialWallState, isFiltered } from "@/lib/wallState";
import { anchorFrom } from "./historyEntry";
import { anchorFor } from "./navigationView";
import { isWall, type AppLocation } from "./routing";
import type { ArtworkAnchor } from "./wallAnchor";

const KEY = "artwall-place";

/** Keep where the user is on the wall without filters, or forget it at the start. */
export function keepPlace(anchor: ArtworkAnchor | null, group: Grouping): void {
  if (!anchor) {
    forgetPlace();
    return;
  }
  try {
    window.localStorage.setItem(KEY, JSON.stringify({ group, anchor }));
  } catch {
    // Storage is blocked or full. The next visit then starts where the last place
    // that could be kept is, or at the start.
  }
}

export function forgetPlace(): void {
  try {
    window.localStorage.removeItem(KEY);
  } catch {
    // Where storage is blocked, nothing is kept.
  }
}

/** The part of the wall that the page opens with. */
export function anchorAtStart(
  location: AppLocation,
  group: Grouping,
): ArtworkAnchor | null {
  return keptPlaceFor(location, group) ?? anchorFor(location, initialWallState);
}

/** Where to go on when Artwall opens at the wall itself. An entry in the history knows
 * better, also when it says the start, and so does an address with filters. */
function keptPlaceFor(
  location: AppLocation,
  group: Grouping,
): ArtworkAnchor | null {
  if (
    window.history.state !== null ||
    !isWall(location) ||
    isFiltered(location.filters)
  ) {
    return null;
  }
  try {
    const kept: unknown = JSON.parse(window.localStorage.getItem(KEY) ?? "null");
    // The same work hangs elsewhere on a wall with other groups.
    return isRecord(kept) && kept.group === group
      ? anchorFrom(kept.anchor)
      : null;
  } catch {
    // Storage is blocked, or what is in it is damaged.
    return null;
  }
}

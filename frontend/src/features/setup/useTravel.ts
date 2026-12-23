import { useState } from "react";

/** What Settings shows, as far as its motion and the focus are about that. */
export interface Stop {
  /** The menu and a part are beside each other. */
  wide: boolean;
  /** The part that is open. Null while only the menu shows. */
  part: string | null;
  level: string | null;
}

/** Where the words of what opened come from. */
export type Side = "below" | "above" | "right" | "left";

export interface Travel {
  /** Null when nothing is to move. */
  from: Side | null;
  /** What showed before. Null at first, and when only the window changed. */
  before: Stop | null;
}

/**
 * Parts stand below each other in the menu, and levels lie behind each other to the
 * right. Without room for both, a part is a level deeper than the menu.
 */
function sideOf(before: Stop, now: Stop, order: string[]): Side {
  if (now.part === null) {
    return "left";
  }
  if (before.part === now.part) {
    return now.level === null ? "left" : "right";
  }
  if (!now.wide) {
    return "right";
  }
  return order.indexOf(now.part) > order.indexOf(before.part ?? "")
    ? "below"
    : "above";
}

/** Follow what Settings shows, to know from where the next thing comes. */
export function useTravel(now: Stop, order: string[]): Travel {
  const [travel, setTravel] = useState<Travel & { now: Stop }>({
    now,
    from: null,
    before: null,
  });
  const last = travel.now;
  if (last.wide !== now.wide) {
    setTravel({ now, from: null, before: null });
  } else if (last.part !== now.part || last.level !== now.level) {
    setTravel({ now, from: sideOf(last, now, order), before: last });
  }
  return travel;
}

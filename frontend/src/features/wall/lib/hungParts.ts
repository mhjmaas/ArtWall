/** What of the hang is in the page: the places in some groups, and the headings. */

import type { WallScroll } from "@/features/wall/hooks/useWallScroll";
import type { Passing } from "@/features/wall/hooks/useWallGlide";
import type { Place } from "@/lib/hangGroups";
import { onDetour } from "./glidePlan";
import type { Hang, HungHeading } from "./hang";

interface HungPlace extends Place {
  position: number;
}

export function hungPlaces(hang: Hang, groups: Iterable<number>): HungPlace[] {
  return [...groups].flatMap((group) =>
    hang.places(group).map((place, index) => ({
      ...place,
      position: hang.firstPosition(group) + index,
    })),
  );
}

/**
 * The headings near the screen, with one more on either side, so that a screen
 * reader always finds the next one.
 */
export function headingsNear(
  hang: Hang,
  { firstGroup, lastGroup, origin, runWidth }: WallScroll,
  passing: Passing | null,
) {
  const sections = new Set<number>();
  const ranges = [[firstGroup, lastGroup], ...(passing?.groups ?? [])];
  for (const [firstNear, lastNear] of ranges) {
    const first = hang.sectionOf(hang.firstPosition(firstNear)) - 1;
    const last = hang.sectionOf(hang.firstPosition(lastNear)) + 1;
    for (let section = Math.max(0, first); section <= last; section += 1) {
      sections.add(section);
    }
  }
  return [...sections].flatMap((section) => {
    const hung = hang.headingOf(section);
    const x =
      hung && passing?.detour ? onDetour(passing.detour, hung.x) : hung?.x;
    // One beyond the run would make it longer.
    const inRun =
      hung &&
      typeof x === "number" &&
      x >= origin &&
      x + hung.width <= origin + runWidth;
    if (!inRun) {
      return [];
    }
    const heading: HungHeading = x === hung.x ? hung : { ...hung, x };
    return [{ position: hang.sectionStart(section), heading }];
  });
}

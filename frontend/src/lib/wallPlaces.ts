/** Where works hang on the wall, also when they hang in several sections. */

import type { SectionList, SectionSummary } from "./api";
import { sectionName, type Labels } from "./labels";
import { repeatsWorks, type SectionId } from "./wallGroups";
import { BATCH_SIZE, worksLabel, type WallState } from "./wallState";

/** An artwork, and the section it is meant in where it can hang in several. */
export interface HungWork {
  artworkId: string;
  section?: SectionId;
}

/** What hangs on the wall, as far as it has loaded. */
export type HungWall = Pick<WallState, "batches" | "sections" | "group">;

/** A section with the positions it has, up to but not including the end. */
interface SectionRange extends Pick<SectionSummary, "key" | "name"> {
  start: number;
  end: number;
}

function findRange(
  sections: SectionList | null,
  wanted: (range: SectionRange) => boolean,
): SectionRange | null {
  let start = 0;
  for (const { key, name, count } of sections?.sections ?? []) {
    const range = { key, name, start, end: start + count };
    if (wanted(range)) {
      return range;
    }
    start = range.end;
  }
  return null;
}

/** Whether a work can hang in several sections of this wall. The sections can be other
 * than was asked for, such as the folders of a saved search. */
export function hangsInSeveral({
  sections,
  group,
}: Pick<HungWall, "sections" | "group">): boolean {
  return repeatsWorks(sections?.group ?? group);
}

/** The section around a position, where a work can hang in several. */
export function repeatingRangeAt(
  wall: Pick<HungWall, "sections" | "group">,
  position: number | null,
): SectionRange | null {
  return position !== null && hangsInSeveral(wall)
    ? findRange(wall.sections, ({ end }) => position < end)
    : null;
}

/** Tell the section around a position apart, where a work can hang in several. */
export function sectionAt(
  wall: Pick<HungWall, "sections" | "group">,
  position: number | null,
): SectionId | undefined {
  const range = repeatingRangeAt(wall, position);
  return range ? { group: wall.group, key: range.key } : undefined;
}

/**
 * Find the position of a loaded artwork, or null when it is not loaded, or not in
 * its section any more. Where it is expected to be counts until that part of the
 * wall has loaded.
 */
export function positionOf(
  { batches, sections, group }: HungWall,
  { artworkId, section }: HungWork,
  expected?: number,
): number | null {
  const inSection = section?.group === group ? section : undefined;
  const range = inSection
    ? findRange(sections, ({ key }) => key === inSection.key)
    : { start: 0, end: Infinity };
  for (const [batch, items] of batches) {
    const first = batch * BATCH_SIZE;
    const index = items.findIndex(
      ({ id }, place) =>
        id === artworkId &&
        range !== null &&
        first + place >= range.start &&
        first + place < range.end,
    );
    if (index >= 0) {
      return first + index;
    }
  }
  return expected === undefined ||
    batches.has(Math.floor(expected / BATCH_SIZE))
    ? null
    : expected;
}

/** Where an artwork is among the others, as in "12 of 745". */
export function positionLabel(position: number, total: number): string {
  return `${(position + 1).toLocaleString("en-GB")} of ${total.toLocaleString("en-GB")}`;
}

/**
 * Where an open artwork is among the others, also when its saved details took it
 * out of them at a gap, or null when it was never among them. Where works can hang
 * in several sections, it is among those of its own.
 */
export function placeLabel(
  wall: Pick<WallState, "sections" | "group" | "total" | "works">,
  position: number | null,
  gap: number | null,
  section: SectionId | undefined,
  labels: Labels,
): string | null {
  const range = repeatingRangeAt(wall, position);
  if (position !== null) {
    return range
      ? `${sectionName(range, wall.group, labels)}, ${positionLabel(position - range.start, range.end - range.start)}`
      : positionLabel(position, wall.total);
  }
  if (gap === null) {
    return null;
  }
  if (wall.total === 0) {
    return "No other works are left";
  }
  if (section?.group !== wall.group) {
    return `No longer among ${worksLabel(wall.works)}`;
  }
  const left = findRange(wall.sections, ({ key }) => key === section.key);
  const name = left ? sectionName(left, wall.group, labels) : "this group";
  return `No longer in ${name}`;
}

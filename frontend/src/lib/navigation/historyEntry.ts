import { isRecord } from "@/lib/guards";
import { isGroup, type SectionId } from "@/lib/wallGroups";
import { tellAddress } from "./homeAssistantFrame";
import type { ArtworkAnchor } from "./wallAnchor";

/**
 * Two entries that belong together by a number: the wall's own, and the one after
 * it for the filters that cover the wall.
 */
export interface SheetPair {
  underSheet?: number;
  sheetOver?: number;
}

/** What the browser's history keeps with an address. */
export type HistoryEntry =
  | ({ anchor: ArtworkAnchor | null } & SheetPair)
  /** An artwork, or a page of its own. */
  | { openedFromWall: boolean; section?: SectionId }
  /** Settings, over the artwork that it was opened from. */
  | { openedFromArtwork: string }
  /** Settings, over the picture that is being added. */
  | { openedFromAdding: true }
  /** Adding a picture, one entry after the first-time setup. */
  | { openedFromFirstSetup: true };

function currentEntry(): Record<string, unknown> {
  const entry: unknown = window.history.state;
  return isRecord(entry) ? entry : {};
}

/** The keys that sections where works hang in several have: the ID of an entry, a saved
 * search, or a code. An earlier Artwall had names, which find no section any more. */
const SECTION_KEY = /^(\d*|favorites|saved-search:.*)$/s;

function readSection(value: unknown): SectionId | undefined {
  return isRecord(value) &&
    isGroup(value.group) &&
    typeof value.key === "string" &&
    SECTION_KEY.test(value.key)
    ? { group: value.group, key: value.key }
    : undefined;
}

/** The section of the wall that the current entry's artwork was opened in. */
export function savedSection(): SectionId | undefined {
  return readSection(currentEntry().section);
}

/** Read the anchor kept with the current history entry. */
export function savedAnchor(): ArtworkAnchor | null {
  return anchorFrom(currentEntry().anchor);
}

/** Make sense of an anchor that the browser kept. */
export function anchorFrom(anchor: unknown): ArtworkAnchor | null {
  if (!isRecord(anchor)) {
    return null;
  }
  const { artworkId, section, position, fraction, keptAt } = anchor;
  if (
    typeof position !== "number" ||
    typeof fraction !== "number" ||
    (typeof keptAt !== "number" && keptAt !== null)
  ) {
    return null;
  }
  return {
    artworkId: typeof artworkId === "string" ? artworkId : undefined,
    section: readSection(section),
    position,
    fraction,
    keptAt,
  };
}

/** Read how the current entry belongs with another one. */
export function savedPair(): SheetPair {
  const { underSheet, sheetOver } = currentEntry();
  return {
    underSheet: typeof underSheet === "number" ? underSheet : undefined,
    sheetOver: typeof sheetOver === "number" ? sheetOver : undefined,
  };
}

export function wasOpenedFromWall(): boolean {
  return currentEntry().openedFromWall === true;
}

/** The artwork that Settings was opened from, if it was. It is before all entries of
 * Settings. */
export function artworkBehindSetup(): string | null {
  const { openedFromArtwork } = currentEntry();
  return typeof openedFromArtwork === "string" ? openedFromArtwork : null;
}

/** Settings was opened over a picture that is being added. */
export function wasOpenedFromAdding(): boolean {
  return currentEntry().openedFromAdding === true;
}

/** Adding a picture was opened from the first-time setup, one entry before it. */
export function wasOpenedFromFirstSetup(): boolean {
  return currentEntry().openedFromFirstSetup === true;
}

/** Settings was opened over a page that waits as it is, one entry before it. */
export function setupIsOverAPage(): boolean {
  return artworkBehindSetup() !== null || wasOpenedFromAdding();
}

/** The page that this one was opened from is right before it, or before all of
 * Settings. */
export function isOnePageFurther(): boolean {
  return wasOpenedFromWall() || wasOpenedFromFirstSetup() || setupIsOverAPage();
}

/** Count the entries of Settings before this one, which are higher levels of it. */
export function setupDepth(): number {
  const { setupDepth: depth } = currentEntry();
  return typeof depth === "number" ? depth : 0;
}

/** Count the entries before this one, to tell Back from Forward. */
export function historyIndex(): number {
  const { index } = currentEntry();
  return typeof index === "number" ? index : 0;
}

export function pushEntry(entry: HistoryEntry, path: string): void {
  window.history.pushState({ ...entry, index: historyIndex() + 1 }, "", path);
  tellAddress();
}

export function replaceEntry(entry: HistoryEntry, path: string): void {
  window.history.replaceState({ ...entry, index: historyIndex() }, "", path);
  tellAddress();
}

/** Give the current entry another address, and leave the rest of it as it is. */
export function replaceAddress(path: string): void {
  window.history.replaceState(window.history.state, "", path);
  tellAddress();
}

/** Give the current entry the address of another artwork, with its section. */
export function replaceArtwork(
  path: string,
  section: SectionId | undefined,
): void {
  window.history.replaceState({ ...currentEntry(), section }, "", path);
  tellAddress();
}

/** Go a level deeper in Settings, which was opened from the same place then. */
export function pushSetupLevel(path: string): void {
  window.history.pushState(
    {
      ...currentEntry(),
      setupDepth: setupDepth() + 1,
      index: historyIndex() + 1,
    },
    "",
    path,
  );
  tellAddress();
}

/** The artwork that Settings was opened from has another Artwork ID now. */
export function replaceArtworkBehindSetup(artworkId: string): void {
  window.history.replaceState(
    { ...currentEntry(), openedFromArtwork: artworkId },
    "",
  );
}

type MoveGuard = () => boolean;
const moveGuards: MoveGuard[] = [];

/**
 * Let one part of the page hold up Back and Forward, by returning true for a move
 * that the rest of the page is not to follow. The last one that asked for it goes
 * first, because its part of the page is on top. Returns a way to stop that.
 */
export function guardMoves(guard: MoveGuard): () => void {
  moveGuards.unshift(guard);
  return () => {
    moveGuards.splice(moveGuards.indexOf(guard), 1);
  };
}

export function isMoveHeld(): boolean {
  return moveGuards.some((guard) => guard());
}

import { isRecord } from "@/lib/api";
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
  /** A page of its own; for Artwall setup, the part that it opened at. */
  | { openedFromWall: boolean; setupPanel?: string; section?: SectionId }
  /** Artwall setup, over the artwork that it was opened from. */
  | { openedFromArtwork: string; setupPanel: string }
  /** The metadata sources, over the form with the details of this artwork. */
  | { openedFromForm: string }
  /** The metadata sources, opened from Artwall setup. */
  | { openedFromSetup: true };

function currentEntry(): Record<string, unknown> {
  const entry: unknown = window.history.state;
  return isRecord(entry) ? entry : {};
}

function readSection(value: unknown): SectionId | undefined {
  return isRecord(value) &&
    isGroup(value.group) &&
    typeof value.key === "string"
    ? { group: value.group, key: value.key }
    : undefined;
}

/** The section of the wall that the current entry's artwork was opened in. */
export function savedSection(): SectionId | undefined {
  return readSection(currentEntry().section);
}

/** Read the anchor kept with the current history entry. */
export function savedAnchor(): ArtworkAnchor | null {
  const { anchor } = currentEntry();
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

/** The part of Artwall setup that its entry opened at, if it says. */
export function savedSetupPanel(): string | undefined {
  const { setupPanel } = currentEntry();
  return typeof setupPanel === "string" ? setupPanel : undefined;
}

/** The artwork whose form is one entry before the metadata sources, if it is. */
export function formBehindSources(): string | null {
  const { openedFromForm } = currentEntry();
  return typeof openedFromForm === "string" ? openedFromForm : null;
}

/** The artwork one entry before Artwall setup, if it is. */
export function artworkBehindSetup(): string | null {
  const { openedFromArtwork } = currentEntry();
  return typeof openedFromArtwork === "string" ? openedFromArtwork : null;
}

/** Tell whether Artwall setup is one entry before the metadata sources. */
export function setupBehindSources(): boolean {
  return currentEntry().openedFromSetup === true;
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

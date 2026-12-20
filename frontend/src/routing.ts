import type { MouseEvent } from "react";
import { filterSearch, filtersFromParameters } from "./filterParameters";
import type { FilterState } from "./wallState";

const DETAIL_PREFIX = "/artwork/";
const SOURCES_PATH = "/sources";
const INVALID_DETAIL_MESSAGE = "This artwork detail URL is invalid.";

export interface DetailLocation {
  artworkId: string | null;
  error: string | null;
}

export interface AppLocation {
  /** Null when no artwork is open. */
  detail: DetailLocation | null;
  /** The page with the metadata sources is open. */
  sources: boolean;
  filters: FilterState;
}

export function wallPath(filters: FilterState): string {
  return `/${filterSearch(filters)}`;
}

/** The address of an artwork among the artworks that match the filters. */
export function detailPath(artworkId: string, filters: FilterState): string {
  return `${DETAIL_PREFIX}${encodeURIComponent(artworkId)}${filterSearch(filters)}`;
}

/** The address of the metadata sources, with the filters of the wall behind it. */
export function sourcesPath(filters: FilterState): string {
  return `${SOURCES_PATH}${filterSearch(filters)}`;
}

/** Read what the browser's address asks for. */
export function currentLocation(): AppLocation {
  const { pathname, search } = window.location;
  return {
    detail: detailLocation(pathname),
    sources: pathname === SOURCES_PATH,
    filters: filtersFromParameters(new URLSearchParams(search)),
  };
}

function detailLocation(pathname: string): DetailLocation | null {
  if (!pathname.startsWith(DETAIL_PREFIX)) {
    return null;
  }
  try {
    const artworkId = decodeURIComponent(pathname.slice(DETAIL_PREFIX.length));
    if (artworkId) {
      return { artworkId, error: null };
    }
  } catch {
    // A broken escape sequence is as useless as no Artwork ID.
  }
  return { artworkId: null, error: INVALID_DETAIL_MESSAGE };
}

export function isPlainLeftClick(event: MouseEvent<HTMLAnchorElement>): boolean {
  return (
    event.button === 0 &&
    !event.metaKey &&
    !event.ctrlKey &&
    !event.shiftKey &&
    !event.altKey
  );
}

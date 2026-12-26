import type { MouseEvent } from "react";
import { fromAddress, toAddress } from "./addressText";
import { withoutPrefix, withPrefix } from "./prefix";
import { filterSearch, filtersFromParameters } from "./filterParameters";
import {
  setupAddress,
  setupPlaceAt,
  SETUP_START,
  type SetupPlace,
} from "./setupPlace";
import type { FilterState } from "@/lib/wallState";

const DETAIL_PREFIX = "/artwork/";
const CURATOR_PATH = "/curator";
const FIRST_SETUP_PATH = "/first-setup";
const ADDING_PATH = "/add";
const FIRST_ADDING_PATH = "/first-setup/add";
const INVALID_DETAIL_MESSAGE = "This artwork detail URL is invalid.";

export interface DetailLocation {
  artworkId: string | null;
  error: string | null;
}

export interface AppLocation {
  /** Null when no artwork is open. */
  detail: DetailLocation | null;
  /** Null when Settings is not open. */
  setup: SetupPlace | null;
  /** The Curator's page is open. */
  curator: boolean;
  /** The first-time setup is open. */
  firstSetup: boolean;
  /** A picture is being added. */
  adding: boolean;
  /** It is added from the first-time setup, which it leads back to. */
  addingInSetup: boolean;
  filters: FilterState;
}

export function wallPath(filters: FilterState): string {
  return withPrefix(`/${filterSearch(filters)}`);
}

/** Whether an address is that of the wall, and of nothing in front of it. */
export function isWall(location: AppLocation): boolean {
  const { detail, setup, curator, firstSetup, adding } = location;
  return !(detail || setup || curator || firstSetup || adding);
}

/** Whether an address is that of the wall with these filters. */
export function isWallWith(filters: FilterState, location: AppLocation): boolean {
  return isWall(location) && wallPath(location.filters) === wallPath(filters);
}

/** The address of an artwork among the artworks that match the filters. */
export function detailPath(artworkId: string, filters: FilterState): string {
  return withPrefix(
    `${DETAIL_PREFIX}${toAddress(artworkId)}${filterSearch(filters)}`,
  );
}

/** The address of a place in Settings, with the filters of the wall behind it. */
export function setupPath(
  filters: FilterState,
  place: SetupPlace = SETUP_START,
): string {
  return withPrefix(`${setupAddress(place)}${filterSearch(filters)}`);
}

/** The address of the Curator's page, with the filters of the wall behind it. */
export function curatorPath(filters: FilterState): string {
  return withPrefix(`${CURATOR_PATH}${filterSearch(filters)}`);
}

/** The address of the first-time setup, with the filters of the wall behind it. */
export function firstSetupPath(filters: FilterState): string {
  return withPrefix(`${FIRST_SETUP_PATH}${filterSearch(filters)}`);
}

/** The address of adding a picture, with the filters of the wall behind it. */
export function addingPath(filters: FilterState): string {
  return withPrefix(`${ADDING_PATH}${filterSearch(filters)}`);
}

/** The address of adding a picture from the first-time setup. It tells the way back also
 * where only the address stays, as in Home Assistant. */
export function firstAddingPath(filters: FilterState): string {
  return withPrefix(`${FIRST_ADDING_PATH}${filterSearch(filters)}`);
}

/** A page that the menu leads to, with its own address. */
export interface PageLink {
  name: string;
  href: string;
  onOpen: () => void;
}

/** Read what the browser's address asks for. */
export function currentLocation(): AppLocation {
  const { search } = window.location;
  const pathname = withoutPrefix(window.location.pathname);
  return {
    detail: detailLocation(pathname),
    setup: setupPlaceAt(pathname),
    curator: pathname === CURATOR_PATH,
    firstSetup: pathname === FIRST_SETUP_PATH,
    adding: pathname === ADDING_PATH || pathname === FIRST_ADDING_PATH,
    addingInSetup: pathname === FIRST_ADDING_PATH,
    filters: filtersFromParameters(new URLSearchParams(search)),
  };
}

function detailLocation(pathname: string): DetailLocation | null {
  if (!pathname.startsWith(DETAIL_PREFIX)) {
    return null;
  }
  const written = pathname.slice(DETAIL_PREFIX.length);
  try {
    // A plain Artwork ID is one that somebody wrote in the address themselves.
    const artworkId = fromAddress(written) ?? decodeURIComponent(written);
    if (artworkId) {
      return { artworkId, error: null };
    }
  } catch {
    // A broken escape sequence is as useless as no Artwork ID.
  }
  return { artworkId: null, error: INVALID_DETAIL_MESSAGE };
}

/** Follow a link in the page itself, unless the browser is to open it elsewhere. */
export function followInPage(open: () => void) {
  return (event: MouseEvent) => {
    if (isPlainLeftClick(event)) {
      event.preventDefault();
      open();
    }
  };
}

export function isPlainLeftClick(event: MouseEvent): boolean {
  return (
    event.button === 0 &&
    !event.metaKey &&
    !event.ctrlKey &&
    !event.shiftKey &&
    !event.altKey
  );
}

/** Where the user is in Settings. Its address tells this, so that a reload stays. */
export interface SetupPlace {
  /** The part that is open. Null for the menu, or its first part where the window has
   * room for both. */
  part: string | null;
  /** What is open a level deeper in that part, such as one of the sources. */
  level: string | null;
}

/** The ways from one place in Settings to another. */
export interface SetupWays {
  /** A level deeper, one entry after this one. */
  deeper: (place: SetupPlace) => void;
  /** A level up, which is the entry before this one if there is one of Settings. */
  up: (place: SetupPlace) => void;
  /** To another part beside the menu, so that Back leads out of Settings and not
   * through every part that was looked at. */
  instead: (place: SetupPlace) => void;
}

/** Where Settings opens when it is opened for nothing in particular. */
export const SETUP_START: SetupPlace = { part: null, level: null };

/** The part with the metadata sources, which has an address of its own. */
export const SOURCES_PART = "sources";

const SETUP_PATH = "/setup";
const SOURCES_PATH = "/sources";

/** Such as /setup, /setup/model, /sources, or /sources/wikidata. */
export function setupAddress({ part, level }: SetupPlace): string {
  const start =
    part === null
      ? SETUP_PATH
      : part === SOURCES_PART
        ? SOURCES_PATH
        : `${SETUP_PATH}/${part}`;
  return part !== null && level !== null ? `${start}/${level}` : start;
}

/** Read what setupAddress wrote. Null for an address outside Settings. */
export function setupPlaceAt(pathname: string): SetupPlace | null {
  const [start, ...rest] = pathname.slice(1).split("/");
  const steps = rest.map((step) => step || null);
  if (`/${start}` === SOURCES_PATH) {
    return { part: SOURCES_PART, level: steps[0] ?? null };
  }
  return `/${start}` === SETUP_PATH
    ? { part: steps[0] ?? null, level: steps[1] ?? null }
    : null;
}

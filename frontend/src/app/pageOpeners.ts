import {
  pushEntry,
  replaceEntry,
  wasOpenedFromAdding,
  wasOpenedFromWall,
} from "@/lib/navigation/historyEntry";
import { WALL, type View } from "@/lib/navigation/navigationView";
import {
  addingPath,
  curatorPath,
  currentLocation,
  firstSetupPath,
  setupPath,
} from "@/lib/navigation/routing";
import { SETUP_START } from "@/lib/navigation/setupPlace";
import type { FilterState } from "@/lib/wallState";
import type { useArtworkEntry } from "./useArtworkEntry";

/** Between a picture that is being added and Settings over it, the one or the other
 * shows, and the picture stays. Null when the browser went anywhere else. */
export function stillAddingAfter(view: View): View | null {
  const { adding, setup } = currentLocation();
  return view.adding && (adding || (setup && wasOpenedFromAdding()))
    ? { ...view, setup }
    : null;
}

interface PageOpenersOptions {
  artworkEntry: ReturnType<typeof useArtworkEntry>;
  view: View;
  filters: FilterState;
  /** Open a page one entry after the wall. */
  openPage: (path: string, page: Partial<View>) => void;
  setView: (view: View) => void;
}

/**
 * The ways to the pages that are neither the wall nor an artwork: Settings, the
 * Curator's page, the first-time setup, and adding a picture.
 */
export function pageOpeners({
  artworkEntry,
  view,
  filters,
  openPage,
  setView,
}: PageOpenersOptions) {
  const openSetup = () => openPage(setupPath(filters), { setup: SETUP_START });
  const openCurator = () =>
    openPage(curatorPath(filters), { curator: true });

  const openFirstSetup = () =>
    openPage(firstSetupPath(filters), { firstSetup: true });

  /** Add a picture, also in the place of the work that the last one became. */
  const openAdding = () => {
    if (view.detail) {
      replaceEntry(
        { openedFromWall: wasOpenedFromWall() },
        addingPath(filters),
      );
      setView({ ...WALL, adding: true });
    } else {
      openPage(addingPath(filters), { adding: true });
    }
  };

  /** Open the first-time setup in the place of the wall, as on a first visit. */
  const startFirstSetup = () => {
    replaceEntry({ openedFromWall: false }, firstSetupPath(filters));
    setView({ ...WALL, firstSetup: true });
  };

  /** Open the Curator's page in the place of the first-time setup. */
  const openCuratorFromFirstSetup = () => {
    replaceEntry({ openedFromWall: wasOpenedFromWall() }, curatorPath(filters));
    setView({ ...WALL, curator: true });
  };

  /** Open Settings at one of its parts, in the place of the Curator's page. */
  const openSetupFromCurator = (part: string) => {
    const place = { part, level: null };
    replaceEntry(
      { openedFromWall: wasOpenedFromWall() },
      setupPath(filters, place),
    );
    setView({ ...WALL, setup: place });
  };

  /** Open a part of Settings over the artwork, which waits as it is, and so does the
   * form with its details. */
  const openSetupFromArtwork = (part: string) => {
    const artworkId = view.detail?.artworkId;
    if (artworkId) {
      const place = { part, level: null };
      artworkEntry.openSetup(artworkId, setupPath(filters, place));
      setView({ ...view, setup: place });
    }
  };

  /** Open a part of Settings over the picture that is being added, which waits as it
   * is with its details. */
  const openSetupFromAdding = (part: string) => {
    const place = { part, level: null };
    pushEntry({ openedFromAdding: true }, setupPath(filters, place));
    setView({ ...view, setup: place });
  };

  return {
    openSetup,
    openCurator,
    openFirstSetup,
    openAdding,
    startFirstSetup,
    openCuratorFromFirstSetup,
    openSetupFromCurator,
    openSetupFromArtwork,
    openSetupFromAdding,
  };
}

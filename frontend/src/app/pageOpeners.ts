import type { Dispatch, RefObject, SetStateAction } from "react";
import { flushSync } from "react-dom";
import { hasKept } from "@/features/adding/leaving/keptPicture";
import {
  pushEntry,
  replaceEntry,
  savedAnchor,
  savedPair,
  wasOpenedFromAdding,
  wasOpenedFromFirstSetup,
  wasOpenedFromWall,
} from "@/lib/navigation/historyEntry";
import {
  openedArtwork,
  WALL,
  type View,
} from "@/lib/navigation/navigationView";
import {
  addingPath,
  curatorPath,
  currentLocation,
  firstAddingPath,
  firstSetupPath,
  setupPath,
  wallPath,
  type AppLocation,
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

/** What an address of adding a picture opens: that, with one from before to go on with, or
 * else the page that it leads to. */
function startOfAdding({
  firstSetup,
  adding,
  addingInSetup,
}: AppLocation): Pick<View, "firstSetup" | "adding" | "addingInSetup"> {
  return hasKept()
    ? { firstSetup, adding, addingInSetup }
    : {
        firstSetup: firstSetup || addingInSetup,
        adding: false,
        addingInSetup: false,
      };
}

/** What the page shows first, at the address that it was loaded at. */
export function startAt(location: AppLocation): View {
  return {
    ...WALL,
    detail: openedArtwork(location),
    setup: location.setup,
    curator: location.curator,
    ...startOfAdding(location),
    finding: savedPair().sheetOver !== undefined,
  };
}

/** Have the address of adding a picture lead to the wall, or to the first-time setup that
 * it was opened from, unless there may be one from before to go on with. */
export function leaveEmptyAdding(): void {
  const { adding, addingInSetup, filters } = currentLocation();
  if (!adding || hasKept()) {
    return;
  }
  if (addingInSetup) {
    replaceEntry({ openedFromWall: false }, firstSetupPath(filters));
  } else {
    replaceEntry({ anchor: savedAnchor() }, wallPath(filters));
  }
}

interface PageOpenersOptions {
  artworkEntry: ReturnType<typeof useArtworkEntry>;
  view: View;
  filters: FilterState;
  /** Open a page one entry after the wall. */
  openPage: (path: string, page: Partial<View>) => void;
  setView: Dispatch<SetStateAction<View>>;
  /** The browser is on its way back, so no other way out is taken. */
  goingBackRef: RefObject<boolean>;
  /** Change to another page than the wall, a moment later. */
  turn: (change: () => void) => void;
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
  goingBackRef,
  turn,
}: PageOpenersOptions) {
  const openSetup = () => openPage(setupPath(filters), { setup: SETUP_START });
  const openCurator = () =>
    openPage(curatorPath(filters), { curator: true });

  const openFirstSetup = () =>
    openPage(firstSetupPath(filters), { firstSetup: true });

  /** Add a picture, also in the place of the work that the last one became. */
  const openAdding = () => {
    if (view.detail) {
      turn(() => {
        replaceEntry(
          { openedFromWall: wasOpenedFromWall() },
          addingPath(filters),
        );
        setView({ ...WALL, adding: true });
      });
    } else {
      openPage(addingPath(filters), { adding: true });
    }
  };

  /** Add a picture from a step of the first-time setup, and come back to that. */
  const openAddingInSetup = () =>
    turn(() => {
      pushEntry({ openedFromFirstSetup: true }, firstAddingPath(filters));
      setView({ ...WALL, adding: true, addingInSetup: true });
    });

  /** Add a picture once the first-time setup is finished, as from the wall. */
  const openAddingAfterSetup = () =>
    turn(() => {
      if (!wasOpenedFromWall()) {
        // Back from the picture leads to the wall, which was never opened yet.
        replaceEntry({ anchor: null }, wallPath(filters));
        pushEntry({ openedFromWall: true }, addingPath(filters));
      } else {
        replaceEntry({ openedFromWall: true }, addingPath(filters));
      }
      setView({ ...WALL, adding: true });
    });

  /** Go to where adding was opened from when there was no picture to go on with after
   * all. */
  const leaveAdding = () => {
    leaveEmptyAdding();
    setView({ ...WALL, firstSetup: view.addingInSetup });
  };

  /** Close Settings over a page that waits behind it, after Back went past both. */
  const uncover = () => {
    if (view.setup) {
      turn(() => setView((latest) => ({ ...latest, setup: null })));
    }
  };

  /** Open the first-time setup in the place of the wall, as on a first visit. */
  const showFirstSetup = () => {
    replaceEntry({ openedFromWall: false }, firstSetupPath(filters));
    setView({ ...WALL, firstSetup: true });
  };
  const startFirstSetup = () => turn(showFirstSetup);

  /** Go back to the first-time setup, now that the picture hangs. */
  const returnToFirstSetup = () =>
    turn(() => {
      // First, so that the page of the picture does not ask about what is saved now.
      flushSync(() => setView({ ...WALL, firstSetup: true }));
      if (wasOpenedFromFirstSetup()) {
        goingBackRef.current = true;
        window.history.back();
      } else {
        showFirstSetup();
      }
    });

  /** Open the Curator's page in the place of Settings or the first-time setup. */
  const openCuratorInPlace = () =>
    turn(() => {
      replaceEntry(
        { openedFromWall: wasOpenedFromWall() },
        curatorPath(filters),
      );
      setView({ ...WALL, curator: true });
    });

  /** Open Settings at one of its parts, in the place of the Curator's page. */
  const openSetupFromCurator = (part: string) => {
    const place = { part, level: null };
    turn(() => {
      replaceEntry(
        { openedFromWall: wasOpenedFromWall() },
        setupPath(filters, place),
      );
      setView({ ...WALL, setup: place });
    });
  };

  /** Open a part of Settings over the artwork, which waits as it is, and so does the
   * form with its details. */
  const openSetupFromArtwork = (part: string) => {
    const artworkId = view.detail?.artworkId;
    if (artworkId) {
      const place = { part, level: null };
      turn(() => {
        artworkEntry.openSetup(artworkId, setupPath(filters, place));
        setView({ ...view, setup: place });
      });
    }
  };

  /** Open a part of Settings over the picture that is being added, which waits as it
   * is with its details. */
  const openSetupFromAdding = (part: string) => {
    const place = { part, level: null };
    turn(() => {
      pushEntry({ openedFromAdding: true }, setupPath(filters, place));
      setView({ ...view, setup: place });
    });
  };

  return {
    openSetup,
    openCurator,
    openFirstSetup,
    openAdding,
    openAddingInSetup,
    openAddingAfterSetup,
    leaveAdding,
    uncover,
    startFirstSetup,
    returnToFirstSetup,
    openCuratorInPlace,
    openSetupFromCurator,
    openSetupFromArtwork,
    openSetupFromAdding,
  };
}

import { useCallback, useEffect, useRef, useState } from "react";
import type { RandomChoice } from "@/lib/api";
import {
  artworkBehindSetup,
  formBehindSources,
  isMoveHeld,
  pushEntry,
  replaceAddress,
  replaceArtwork,
  replaceEntry,
  savedPair,
  savedSetupPanel,
  setupBehindSources,
  wasOpenedFromWall,
} from "@/lib/navigation/historyEntry";
import {
  anchorFor,
  centered,
  openedArtwork,
  WALL,
  type View,
} from "@/lib/navigation/navigationView";
import {
  currentLocation,
  type AppLocation,
  detailPath,
  setupPath,
  wallPath,
} from "@/lib/navigation/routing";
import { pageOpeners } from "./pageOpeners";
import { useDetailCheck } from "./useDetailCheck";
import { useFormEntry } from "./useFormEntry";
import { useChosenGroup } from "@/features/wall/hooks/useChosenGroup";
import { useWallData } from "@/features/wall/hooks/useWallData";
import { useRandomOpening } from "./useRandomOpening";
import { useWallEntry } from "./useWallEntry";
import { useWallReturn } from "./useWallReturn";
import { groupOfFilters } from "@/lib/filterGrouping";
import type { Grouping, SectionId } from "@/lib/wallGroups";
import { positionOf, sectionAt } from "@/lib/wallPlaces";
import {
  initialFilters,
  initialWallState,
  type FilterState,
} from "@/lib/wallState";

/** Whether an address is that of the wall with these filters. */
function isWallWith(filters: FilterState, location: AppLocation): boolean {
  const { detail, sources, setup, curator, firstSetup } = location;
  const onPage = detail || sources || setup || curator || firstSetup;
  return !onPage && wallPath(location.filters) === wallPath(filters);
}

/**
 * Move between the wall and its artworks, and keep the browser's history in step.
 * The wall's entry holds the filters and the anchor. A detail page is one entry
 * after it, whichever artworks it goes on to, and so are the metadata sources,
 * Settings, and the Curator's page, which Settings can take the place of. The
 * sources that Settings opens are one entry after that.
 * Filters that cover the wall are one entry after it too, so that Back closes them.
 * The wall keeps what was chosen.
 */
export function useNavigation() {
  const [startLocation] = useState(currentLocation);
  // Settings stays behind the sources that it opened, after a reload too.
  const setupShown = ({ setup, sources }: AppLocation) =>
    setup || (sources && setupBehindSources());
  const [view, setView] = useState<View>({
    ...WALL,
    detail: openedArtwork(startLocation),
    sources: startLocation.sources,
    setup: setupShown(startLocation),
    curator: startLocation.curator,
    firstSetup: startLocation.firstSetup,
    finding: savedPair().sheetOver !== undefined,
  });
  const [startAnchor] = useState(() => anchorFor(startLocation, initialWallState));
  // On a detail page its artwork is the anchor, so loading follows that.
  const anchorRef = useRef(startAnchor);
  const [chosenGroup, storeGroup] = useChosenGroup();
  const wall = useWallData(startLocation.filters, chosenGroup, anchorRef);
  const { filters, state } = wall;
  // Why the detail page closed by itself.
  const [closedNote, setClosedNote] = useState<string | null>(null);
  const goingBackRef = useRef(false);
  // An edit may take its artwork out of the result set, which is no surprise then.
  const editedRef = useRef<string | null>(null);
  const wallEntry = useWallEntry(anchorRef, state, filters);
  const { pairRef, save: saveWall } = wallEntry;
  const formEntry = useFormEntry(filters);
  // What to do once Back has closed the filters.
  const afterSheetRef = useRef<(() => void) | undefined>(undefined);
  const wallReturn = useWallReturn(view, filters, state);

  const followHistory = () => {
    wallEntry.cancel();
    goingBackRef.current = false;
    const formShown = view.editing ? formEntry.shown() : null;
    if (formShown && view.detail?.artworkId) {
      if (formShown === "form") {
        // Its artwork may have another Artwork ID since.
        replaceAddress(detailPath(view.detail.artworkId, filters));
      }
      setView({ ...view, sources: formShown === "sources" });
      return;
    }
    const location = currentLocation();
    if (view.trip?.fromDetail && isWallWith(filters, location)) {
      // Back from the work on its way. The wall stays where the trip is now.
      pairRef.current = savedPair();
      setView(WALL);
      wallEntry.saveSoon();
      return;
    }
    const { detail, sources, setup, curator, firstSetup } = location;
    const openId = view.detail?.artworkId;
    if (openId && (view.setup ? detail : artworkBehindSetup() === openId)) {
      // The artwork waits behind Settings as it is, with the mat that was chosen.
      if (view.setup) {
        // It may have another Artwork ID since.
        replaceAddress(detailPath(openId, filters));
      }
      setView({ ...view, setup: !view.setup });
      return;
    }
    const before = pairRef.current;
    const now = savedPair();
    const after = afterSheetRef.current;
    pairRef.current = now;
    afterSheetRef.current = undefined;
    const covering = now.sheetOver !== undefined;
    const closed =
      before.sheetOver !== undefined && before.sheetOver === now.underSheet;
    const openedAgain =
      before.underSheet !== undefined && before.underSheet === now.sheetOver;
    if (closed || openedAgain) {
      // Both are the same wall. This entry may still have older filters.
      saveWall();
      setView({ ...WALL, finding: covering });
      after?.();
      return;
    }
    wall.returnTo(location.filters, anchorFor(location, state));
    const staysOpen =
      view.finding &&
      before.sheetOver === undefined &&
      !detail &&
      !sources &&
      !setup &&
      !curator &&
      !firstSetup;
    setView({
      ...WALL,
      detail: openedArtwork(location),
      sources,
      setup: setupShown(location),
      curator,
      firstSetup,
      finding: covering || staysOpen,
    });
  };
  const followHistoryRef = useRef(followHistory);
  followHistoryRef.current = followHistory;
  const wallReturnRef = useRef(wallReturn);
  wallReturnRef.current = wallReturn;
  useEffect(() => {
    const follow = (event: PopStateEvent) => {
      if (!isMoveHeld()) {
        // At once, and not only when the zoom that may follow changes the page.
        stopTrip();
        wallReturnRef.current.followHistory(event, () =>
          followHistoryRef.current(),
        );
      }
    };
    window.addEventListener("popstate", follow);
    return () => {
      window.removeEventListener("popstate", follow);
      wallEntry.cancel();
    };
  }, []);

  const changeFilters = (next: FilterState) => {
    wall.restart(next, null);
    wallEntry.saveSoon();
  };

  /** Group the wall by something else, from its start. */
  const chooseGroup = (group: Grouping) => {
    storeGroup(group);
    wall.regroup(group);
    wallEntry.saveSoon();
  };

  /** Open the filters, with a history entry when they cover the wall. */
  const openFilters = (covering: boolean) => {
    if (view.finding) {
      return;
    }
    if (covering) {
      const pair = Date.now();
      pairRef.current = { underSheet: pair };
      saveWall();
      pairRef.current = { sheetOver: pair };
      pushEntry(
        { anchor: anchorRef.current, ...pairRef.current },
        wallPath(filters),
      );
    }
    setView({ ...view, finding: true });
  };

  const closeFilters = (after?: () => void) => {
    if (pairRef.current.sheetOver === undefined) {
      setView({ ...view, finding: false });
      after?.();
    } else if (!goingBackRef.current) {
      // For the way forward again.
      saveWall();
      goingBackRef.current = true;
      afterSheetRef.current = after;
      window.history.back();
    }
  };

  const showDetail = (
    artworkId: string,
    moved: boolean,
    chosen: RandomChoice | null,
    section: SectionId | undefined,
    editing = false,
  ) => {
    setClosedNote(null);
    const position = positionOf(
      state,
      { artworkId, section },
      chosen?.position,
    );
    anchorRef.current = centered(artworkId, position, section);
    setView({
      ...WALL,
      detail: { artworkId, error: null, section },
      moved,
      chosen,
      editing,
      sources: editing && view.sources,
      setup: view.setup,
    });
    if (position === null) {
      // The part of the wall around it is still to load.
      void wall.reload();
    }
  };

  const openFromWall = (
    artworkId: string,
    position: number | null,
    chosen: RandomChoice | null,
    atOnce = false,
  ) => {
    const section = sectionAt(state, position);
    // Now, as a key may still move the wall while the zoom starts.
    saveWall();
    const open = () => {
      pairRef.current = {};
      pushEntry(
        { openedFromWall: true, section },
        detailPath(artworkId, filters),
      );
      showDetail(artworkId, false, chosen, section);
    };
    return wallReturn.open(artworkId, position, open, atOnce);
  };
  /** Open an artwork, at its place on the wall if it was opened there. */
  const openDetail = (artworkId: string, position: number | null = null) =>
    closeFilters(() => void openFromWall(artworkId, position, null));

  /** Open a page of its own, one entry after the wall. */
  const openPage = (path: string, page: Partial<View>) =>
    closeFilters(() => {
      saveWall();
      pairRef.current = {};
      pushEntry({ openedFromWall: true }, path);
      setClosedNote(null);
      setView({ ...WALL, ...page });
    });
  const pages = pageOpeners({ view, filters, openPage, setView });

  /** Open a work that the Curator finished, one entry after its page. */
  const openDetailFromCurator = (artworkId: string) => {
    pushEntry({ openedFromWall: false }, detailPath(artworkId, initialFilters));
    setClosedNote(null);
    // It may not match the filters that the wall had.
    wall.returnTo(
      initialFilters,
      centered(artworkId, positionOf(state, { artworkId })),
    );
    setView({ ...WALL, detail: { artworkId, error: null } });
  };

  /** Open the metadata sources over the form, which stays as it is. */
  const openSourcesFromForm = (artworkId: string) => {
    formEntry.openSources(artworkId);
    setView({ ...view, sources: true });
  };

  /** Go on to another artwork in place of the current one. */
  const goOnTo = (
    artworkId: string,
    section: SectionId | undefined,
    chosen: RandomChoice | null = null,
    editing = false,
  ) => {
    if (view.sources) {
      formEntry.follow(artworkId);
    } else if (view.setup) {
      replaceEntry(
        {
          openedFromArtwork: artworkId,
          setupPanel: savedSetupPanel() ?? "",
        },
        setupPath(filters),
      );
    } else {
      replaceArtwork(detailPath(artworkId, filters), section);
    }
    showDetail(artworkId, true, chosen, section, editing);
  };

  /** Go on to the artwork at another place on the wall. */
  const moveTo = (artworkId: string, position: number) =>
    goOnTo(artworkId, sectionAt(state, position));

  /** Stay with an artwork that has another Artwork ID now. */
  const follow = (artworkId: string) => {
    if (editedRef.current === view.detail?.artworkId) {
      editedRef.current = artworkId;
    }
    goOnTo(artworkId, view.detail?.section, null, view.editing);
  };

  /** Keep the artwork open whatever becomes of it, as while it is edited: the
   * Curator curates it now. */
  const keepOpen = () => {
    editedRef.current = view.detail?.artworkId ?? null;
  };

  /** Open or close the form with the details of the artwork. */
  const changeEditing = (editing: boolean) => {
    if (editing) {
      editedRef.current = view.detail?.artworkId ?? null;
      formEntry.start();
    }
    // A form that closes behind the metadata sources leaves those open.
    setView((latest) => ({
      ...latest,
      editing,
      sources: latest.sources && !editing,
    }));
  };

  const { openRandom, glideRef, stopTrip } = useRandomOpening({
    view,
    setView,
    state,
    filters,
    anchorRef,
    wallReturn,
    closeFilters,
    openFromWall,
    showDetail,
    goOnTo,
  });

  /** Leave a page for the one it was opened from, or else for the wall. */
  const closePage = () => {
    if (goingBackRef.current) {
      return;
    }
    if (
      wasOpenedFromWall() ||
      formBehindSources() !== null ||
      artworkBehindSetup() !== null ||
      setupBehindSources()
    ) {
      goingBackRef.current = true;
      window.history.back();
      return;
    }
    const artworkId = view.detail?.artworkId;
    const expected = view.chosen?.position;
    // Before anything has loaded, the artwork may still turn out to hang there.
    const loaded = state.batches.size > 0 && !state.loading;
    const outside =
      !artworkId ||
      (loaded &&
        positionOf(
          state,
          { artworkId, section: view.detail?.section },
          expected,
        ) === null);
    const leave = () => {
      pushEntry({ anchor: anchorRef.current }, wallPath(filters));
      setView(WALL);
    };
    if (outside) {
      anchorRef.current = null;
      leave();
    } else {
      wallReturn.close(leave);
    }
  };

  const missing = useDetailCheck({
    check: state.anchorCheck,
    shownId: view.detail?.artworkId,
    editing: view.editing,
    editedId: editedRef.current,
    onFollow: follow,
    onLeave: (reason) => {
      setClosedNote(reason);
      if (wasOpenedFromWall()) {
        closePage();
      } else {
        // Its address leads nowhere now.
        replaceEntry({ anchor: anchorRef.current }, wallPath(filters));
        setView(WALL);
      }
    },
  });

  /** Leave an artwork for the start of a wall with other filters. */
  const openWall = (next: FilterState) => {
    pushEntry({ anchor: null }, wallPath(next));
    wall.restart(next, null);
    setView(WALL);
  };

  /** Load the page anew at the wall, without anything that it has now. */
  const loadAnew = () => {
    wallEntry.cancel();
    // Not with an address to go to: Home Assistant would open Settings again there.
    replaceEntry({ anchor: null }, wallPath(initialFilters));
    window.location.reload();
  };

  return {
    ...pages,
    wall,
    view,
    anchorRef,
    revealRef: wallReturn.revealRef,
    closedNote,
    forgetClosedNote: useCallback(() => setClosedNote(null), []),
    glideRef,
    saveWallSoon: () => {
      // Not over the address of the work that the wall is on its way to.
      if (!view.trip?.fromDetail) {
        wallEntry.saveSoon();
      }
    },
    changeFilters,
    grouping: {
      chosen: chosenGroup,
      byFilters: groupOfFilters(filters) !== null,
      choose: chooseGroup,
    },
    openFilters,
    closeFilters,
    openDetail,
    openRandom,
    moveTo,
    follow,
    changeEditing,
    keepOpen,
    missing,
    closePage,
    openSourcesFromForm,
    openDetailFromCurator,
    openWall,
    loadAnew,
  };
}

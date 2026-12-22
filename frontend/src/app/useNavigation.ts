import { useCallback, useEffect, useRef, useState } from "react";
import type { RandomChoice } from "@/lib/api";
import {
  artworkBehindSetup,
  formBehindSources,
  isMoveHeld,
  pushEntry,
  replaceAddress,
  replaceEntry,
  savedPair,
  savedSetupPanel,
  setupBehindSources,
  wasOpenedFromWall,
} from "@/lib/navigation/historyEntry";
import {
  anchorFor,
  centered,
  WALL,
  type View,
} from "@/lib/navigation/navigationView";
import {
  currentLocation,
  curatorPath,
  firstSetupPath,
  type AppLocation,
  detailPath,
  setupPath,
  sourcesPath,
  wallPath,
} from "@/lib/navigation/routing";
import { useDetailCheck } from "./useDetailCheck";
import { useFormEntry } from "./useFormEntry";
import { useWallData } from "@/features/wall/hooks/useWallData";
import { useWallEntry } from "./useWallEntry";
import { useWallReturn } from "./useWallReturn";
import { initialFilters, positionOf, type FilterState } from "@/lib/wallState";

/**
 * Move between the wall and its artworks, and keep the browser's history in step.
 * The wall's entry holds the filters and the anchor. A detail page is one entry
 * after it, whichever artworks it goes on to, and so are the metadata sources,
 * Artwall setup, and the Curator's page, which setup can take the place of. The
 * sources that setup opens are one entry after that.
 * Filters that cover the wall are one entry after it too, so that Back closes them.
 * The wall keeps what was chosen.
 */
export function useNavigation() {
  const [startLocation] = useState(currentLocation);
  // Artwall setup stays behind the sources that it opened, after a reload too.
  const setupShown = ({ setup, sources }: AppLocation) =>
    setup || (sources && setupBehindSources());
  const [view, setView] = useState<View>({
    ...WALL,
    detail: startLocation.detail,
    sources: startLocation.sources,
    setup: setupShown(startLocation),
    curator: startLocation.curator,
    firstSetup: startLocation.firstSetup,
    finding: savedPair().sheetOver !== undefined,
  });
  const [startAnchor] = useState(() => anchorFor(startLocation, new Map()));
  // On a detail page its artwork is the anchor, so loading follows that.
  const anchorRef = useRef(startAnchor);
  const wall = useWallData(startLocation.filters, anchorRef);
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
  const wallReturn = useWallReturn(view, filters, state.batches);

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
    const { detail, sources, setup, curator, firstSetup } = location;
    const openId = view.detail?.artworkId;
    if (openId && (view.setup ? detail : artworkBehindSetup() === openId)) {
      // The artwork waits behind the setup as it is, with the mat that was chosen.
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
    wall.returnTo(location.filters, anchorFor(location, state.batches));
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
      detail,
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
    editing = false,
  ) => {
    setClosedNote(null);
    const position = positionOf(state.batches, artworkId, chosen?.position);
    anchorRef.current = centered(artworkId, position);
    setView({
      ...WALL,
      detail: { artworkId, error: null },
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

  const openFromWall = (artworkId: string, chosen: RandomChoice | null) => {
    // Now, as a key may still move the wall while the zoom starts.
    saveWall();
    wallReturn.open(artworkId, () => {
      pairRef.current = {};
      pushEntry({ openedFromWall: true }, detailPath(artworkId, filters));
      showDetail(artworkId, false, chosen);
    });
  };
  const openDetail = (artworkId: string, chosen: RandomChoice | null = null) =>
    closeFilters(() => openFromWall(artworkId, chosen));

  /** Open a page of its own, one entry after the wall. */
  const openPage = (path: string, page: Partial<View>) =>
    closeFilters(() => {
      saveWall();
      pairRef.current = {};
      pushEntry({ openedFromWall: true }, path);
      setClosedNote(null);
      setView({ ...WALL, ...page });
    });
  const openSources = () => openPage(sourcesPath(filters), { sources: true });
  const openSetup = () => openPage(setupPath(filters), { setup: true });
  const openCurator = () =>
    openPage(curatorPath(filters), { curator: true });

  const openFirstSetup = () =>
    openPage(firstSetupPath(filters), { firstSetup: true });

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

  /** Open a work that the Curator finished, one entry after its page. */
  const openDetailFromCurator = (artworkId: string) => {
    pushEntry({ openedFromWall: false }, detailPath(artworkId, initialFilters));
    setClosedNote(null);
    // It may not match the filters that the wall had.
    wall.returnTo(
      initialFilters,
      centered(artworkId, positionOf(state.batches, artworkId)),
    );
    setView({ ...WALL, detail: { artworkId, error: null } });
  };

  /** Open Artwall setup at one of its parts, in the place of the Curator's page. */
  const openSetupFromCurator = (panel: string) => {
    replaceEntry(
      { openedFromWall: wasOpenedFromWall(), setupPanel: panel },
      setupPath(filters),
    );
    setView({ ...WALL, setup: true });
  };

  /** Open a part of Artwall setup over the artwork, which waits as it is. */
  const openSetupFromArtwork = (panel: string) => {
    const artworkId = view.detail?.artworkId;
    if (artworkId) {
      pushEntry(
        { openedFromArtwork: artworkId, setupPanel: panel },
        setupPath(filters),
      );
      setView({ ...view, setup: true });
    }
  };

  /** Open the metadata sources over Artwall setup, one entry after it. */
  const openSourcesFromSetup = () => {
    pushEntry({ openedFromSetup: true }, sourcesPath(filters));
    setView({ ...WALL, setup: true, sources: true });
  };

  /** Open the metadata sources over the form, which stays as it is. */
  const openSourcesFromForm = (artworkId: string) => {
    formEntry.openSources(artworkId);
    setView({ ...view, sources: true });
  };

  /** Go on to another artwork in place of the current one. */
  const moveTo = (
    artworkId: string,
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
      replaceAddress(detailPath(artworkId, filters));
    }
    showDetail(artworkId, true, chosen, editing);
  };

  /** Stay with an artwork that has another Artwork ID now. */
  const follow = (artworkId: string) => {
    if (editedRef.current === view.detail?.artworkId) {
      editedRef.current = artworkId;
    }
    moveTo(artworkId, null, view.editing);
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

  const openRandom = (choice: RandomChoice) => {
    if (view.editing) {
      // It was asked for before that, and would take the form away.
      return;
    }
    const open = view.detail ? moveTo : openDetail;
    open(choice.artwork.id, choice);
  };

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
      (loaded && positionOf(state.batches, artworkId, expected) === null);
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

  return {
    wall,
    view,
    anchorRef,
    revealRef: wallReturn.revealRef,
    closedNote,
    forgetClosedNote: useCallback(() => setClosedNote(null), []),
    saveWallSoon: wallEntry.saveSoon,
    changeFilters,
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
    openSources,
    openSourcesFromForm,
    openSetup,
    openSourcesFromSetup,
    openCurator,
    openDetailFromCurator,
    openSetupFromCurator,
    openSetupFromArtwork,
    openFirstSetup,
    startFirstSetup,
    openCuratorFromFirstSetup,
    openWall,
  };
}

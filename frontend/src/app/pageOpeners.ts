import {
  pushEntry,
  replaceEntry,
  wasOpenedFromWall,
} from "@/lib/navigation/historyEntry";
import { WALL, type View } from "@/lib/navigation/navigationView";
import {
  curatorPath,
  firstSetupPath,
  setupPath,
  sourcesPath,
} from "@/lib/navigation/routing";
import type { FilterState } from "@/lib/wallState";

interface PageOpenersOptions {
  view: View;
  filters: FilterState;
  /** Open a page one entry after the wall. */
  openPage: (path: string, page: Partial<View>) => void;
  setView: (view: View) => void;
}

/**
 * The ways to the pages that are neither the wall nor an artwork: the metadata
 * sources, Artwall setup, the Curator's page, and the first-time setup.
 */
export function pageOpeners({
  view,
  filters,
  openPage,
  setView,
}: PageOpenersOptions) {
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

  return {
    openSources,
    openSetup,
    openCurator,
    openFirstSetup,
    startFirstSetup,
    openCuratorFromFirstSetup,
    openSetupFromCurator,
    openSetupFromArtwork,
    openSourcesFromSetup,
  };
}

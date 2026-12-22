import { useEffect, useState } from "react";
import ArtworkDetail from "./ArtworkDetail";
import ArtworkWall from "./ArtworkWall";
import DetailPage from "./DetailPage";
import {
  artworkBehindSetup,
  formBehindSources,
  savedSetupPanel,
  setupBehindSources,
} from "@/lib/navigation/historyEntry";
import {
  curatorPath,
  detailPath,
  firstSetupPath,
  setupPath,
  sourcesPath,
  wallPath,
} from "@/lib/navigation/routing";
import SetupScreen, { FRAMES_PANEL, MODEL_PANEL } from "./SetupScreen";
import FirstSetupScreen from "./FirstSetupScreen";
import { useFirstSetup } from "@/features/first-setup/useFirstSetup";
import CuratorPage from "@/features/curator/CuratorPage";
import SourcesPage from "@/features/lookup/SourcesPage";
import { forgetEveryDraft } from "@/features/edit/drafts";
import { useNavigation } from "./useNavigation";
import { WallWords } from "@/components/WallMessage";
import { useFrames } from "@/hooks/useFrames";
import { useChosenRows } from "@/features/wall/hooks/useChosenRows";
import { useLights } from "@/features/wall/hooks/useLights";
import { useRandomWork } from "@/features/random-work/useRandomWork";
import { initialFilters, type FilterState } from "@/lib/wallState";

export default function App() {
  const navigation = useNavigation();
  const { wall, changeFilters } = navigation;
  const { state, filters } = wall;
  const { detail, sources, setup, curator, firstSetup, moved, chosen, finding } =
    navigation.view;
  const firstTime = useFirstSetup();
  const { progress } = firstTime;
  const neverOpened = progress !== null && !progress.finished && !progress.step;
  const [chosenRows, chooseRows] = useChosenRows();
  // The panel that asks what the Curator is to curate again, on the wall.
  const [curatingAgain, setCuratingAgain] = useState(false);
  const lights = useLights();
  const frames = useFrames();
  const random = useRandomWork({
    filters,
    state,
    view: navigation.view,
    onOpen: navigation.openRandom,
    onNothingLeft: () => void wall.reload(),
  });

  // The setup opens by itself once, on the first visit to the wall.
  const atWall = !detail && !sources && !setup && !curator && !firstSetup;
  useEffect(() => {
    if (neverOpened && atWall) {
      navigation.startFirstSetup();
      firstTime.goTo("folders");
    }
  }, [neverOpened, atWall]);

  const openOnly = (chosen: Partial<FilterState>) =>
    navigation.openWall({ ...initialFilters, ...chosen });

  const formArtworkId = sources ? formBehindSources() : null;
  /** The way back from the metadata sources, to where they were opened. */
  const sourcesBack = () => {
    if (setup && setupBehindSources()) {
      return { label: "Back to setup", href: setupPath(filters) };
    }
    if (formArtworkId === null) {
      return { label: "Back to the wall", href: wallPath(filters) };
    }
    return {
      // After a reload, the form is not there any more.
      label: navigation.view.editing
        ? "Back to editing"
        : "Back to the artwork",
      href: detailPath(formArtworkId, filters),
    };
  };
  const sourcesPage = sources && (
    <SourcesPage back={sourcesBack()} onClose={navigation.closePage} />
  );
  if (sourcesPage && !detail) {
    return sourcesPage;
  }

  const artworkId = setup ? artworkBehindSetup() : null;
  const setupPage = setup && (
    <SetupScreen
      startPanel={savedSetupPanel()}
      frames={frames}
      back={
        artworkId === null
          ? { label: "Back to the wall", href: wallPath(filters) }
          : {
              label: "Back to the artwork",
              href: detailPath(artworkId, filters),
            }
      }
      sourcesHref={sourcesPath(filters)}
      onOpenSources={navigation.openSourcesFromSetup}
      onStartedOver={() => {
        forgetEveryDraft();
        navigation.loadAnew();
      }}
      onClose={navigation.closePage}
    />
  );
  if (setupPage && !detail) {
    return setupPage;
  }

  if (firstSetup) {
    return (
      <FirstSetupScreen
        setup={firstTime}
        frames={frames}
        onLater={navigation.closePage}
        onCurating={navigation.openCuratorFromFirstSetup}
      />
    );
  }

  if (curator) {
    return (
      <CuratorPage
        back={{ label: "Back to the wall", href: wallPath(filters) }}
        onClose={navigation.closePage}
        onOpenModel={() => navigation.openSetupFromCurator(MODEL_PANEL)}
        onCurateAgain={() => {
          setCuratingAgain(true);
          navigation.closePage();
        }}
        links={{
          status: (status) => {
            const only = { ...initialFilters, selectedStatuses: [status] };
            return {
              href: wallPath(only),
              onOpen: () => navigation.openWall(only),
            };
          },
          work: (id) => ({
            href: detailPath(id, initialFilters),
            onOpen: () => navigation.openDetailFromCurator(id),
          }),
        }}
      />
    );
  }

  if (!detail) {
    return (
      <ArtworkWall
        filters={filters}
        state={state}
        chosenRows={chosenRows}
        onRowsChange={chooseRows}
        lights={lights}
        grouping={navigation.grouping}
        random={random}
        frames={frames}
        anchorRef={navigation.anchorRef}
        revealRef={navigation.revealRef}
        onAnchor={navigation.saveWallSoon}
        closedNote={navigation.closedNote}
        onClosedNoteRead={navigation.forgetClosedNote}
        finding={finding}
        onOpenFilters={navigation.openFilters}
        onCloseFilters={() => navigation.closeFilters()}
        onOpenDetail={navigation.openDetail}
        curatingAgain={curatingAgain}
        onCuratingAgainChange={setCuratingAgain}
        curatorLink={{
          name: "Open the Curator",
          href: curatorPath(filters),
          onOpen: navigation.openCurator,
        }}
        setupLinks={[
          ...(progress?.step && !progress.finished
            ? [
                {
                  name: "Finish setting up",
                  href: firstSetupPath(filters),
                  onOpen: navigation.openFirstSetup,
                  waiting: true,
                },
              ]
            : []),
          {
            name: "Artwall setup",
            href: setupPath(filters),
            onOpen: navigation.openSetup,
          },
          {
            name: "Metadata sources",
            href: sourcesPath(filters),
            onOpen: navigation.openSources,
          },
        ]}
        onShow={wall.showPositions}
        onFiltersChange={changeFilters}
        onSavedSearchesChange={wall.savedSearchesChanged}
        onRescan={() => void wall.rescan()}
        onReload={() => void wall.reload()}
      />
    );
  }

  if (detail.artworkId === null) {
    return (
      <DetailPage
        wallHref={wallPath(filters)}
        onClose={navigation.closePage}
        random={random}
      >
        <WallWords
          heading="h1"
          role="alert"
          title="This artwork could not be found"
          text={detail.error ?? undefined}
        />
      </DetailPage>
    );
  }

  return (
    <>
      <ArtworkDetail
        artworkId={detail.artworkId}
        section={detail.section}
        moved={moved}
        chosen={chosen}
        random={random}
        state={state}
        filters={filters}
        editingOpen={navigation.view.editing}
        onEditingChange={navigation.changeEditing}
        missing={navigation.missing}
        onEdited={wall.artworkEdited}
        onCurating={navigation.keepOpen}
        onFollow={navigation.follow}
        onMove={navigation.moveTo}
        onShow={wall.showPositions}
        onReload={() => void wall.reload()}
        onClose={navigation.closePage}
        onFavoriteChange={wall.favoriteChanged}
        onOpenWall={openOnly}
        frames={frames}
        onSetUpFrames={() => navigation.openSetupFromArtwork(FRAMES_PANEL)}
        covered={sources || setup}
        sourcesHref={sourcesPath(filters)}
        onOpenSources={navigation.openSourcesFromForm}
      />
      {sourcesPage}
      {setupPage}
    </>
  );
}

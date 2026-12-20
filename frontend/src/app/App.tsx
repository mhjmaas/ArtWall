import ArtworkDetail from "./ArtworkDetail";
import ArtworkWall from "./ArtworkWall";
import DetailPage from "./DetailPage";
import { formBehindSources } from "@/lib/navigation/historyEntry";
import { detailPath, sourcesPath, wallPath } from "@/lib/navigation/routing";
import SourcesPage from "@/features/lookup/SourcesPage";
import { useNavigation } from "./useNavigation";
import { WallWords } from "@/components/WallMessage";
import { useChosenRows } from "@/features/wall/hooks/useChosenRows";
import { useLights } from "@/features/wall/hooks/useLights";
import { useRandomWork } from "@/features/random-work/useRandomWork";
import { initialFilters, type FilterState } from "@/lib/wallState";

export default function App() {
  const navigation = useNavigation();
  const { wall, changeFilters } = navigation;
  const { state, filters } = wall;
  const { detail, sources, moved, chosen, finding } = navigation.view;
  const [chosenRows, chooseRows] = useChosenRows();
  const lights = useLights();
  const random = useRandomWork({
    filters,
    state,
    view: navigation.view,
    onOpen: navigation.openRandom,
    onNothingLeft: () => void wall.reload(),
  });

  const openOnly = (chosen: Partial<FilterState>) =>
    navigation.openWall({ ...initialFilters, ...chosen });

  const formArtworkId = sources ? formBehindSources() : null;
  const sourcesPage = sources && (
    <SourcesPage
      back={
        formArtworkId === null
          ? { label: "Back to the wall", href: wallPath(filters) }
          : {
              // After a reload, the form is not there any more.
              label: navigation.view.editing
                ? "Back to editing"
                : "Back to the artwork",
              href: detailPath(formArtworkId, filters),
            }
      }
      onClose={navigation.closePage}
    />
  );
  if (sourcesPage && !detail) {
    return sourcesPage;
  }

  if (!detail) {
    return (
      <ArtworkWall
        filters={filters}
        state={state}
        chosenRows={chosenRows}
        onRowsChange={chooseRows}
        lights={lights}
        random={random}
        anchorRef={navigation.anchorRef}
        revealRef={navigation.revealRef}
        onAnchor={navigation.saveWallSoon}
        closedNote={navigation.closedNote}
        onClosedNoteRead={navigation.forgetClosedNote}
        finding={finding}
        onOpenFilters={navigation.openFilters}
        onCloseFilters={() => navigation.closeFilters()}
        onOpenDetail={navigation.openDetail}
        sourcesHref={sourcesPath(filters)}
        onOpenSources={navigation.openSources}
        onShow={wall.showPositions}
        onFiltersChange={changeFilters}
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
        moved={moved}
        chosen={chosen}
        random={random}
        state={state}
        filters={filters}
        editingOpen={navigation.view.editing}
        onEditingChange={navigation.changeEditing}
        missing={navigation.missing}
        onEdited={wall.artworkEdited}
        onFollow={navigation.follow}
        onMove={navigation.moveTo}
        onShow={wall.showPositions}
        onReload={() => void wall.reload()}
        onClose={navigation.closePage}
        onFavoriteChange={wall.favoriteChanged}
        onOpenWall={openOnly}
        covered={sources}
        sourcesHref={sourcesPath(filters)}
        onOpenSources={navigation.openSourcesFromForm}
      />
      {sourcesPage}
    </>
  );
}

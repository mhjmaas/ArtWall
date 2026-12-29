import { useEffect, useState } from "react";
import { flushSync } from "react-dom";
import AddingPages from "@/app/adding/AddingPages";
import ArtworkDetail from "./ArtworkDetail";
import ArtworkWall from "./ArtworkWall";
import DetailPage from "./DetailPage";
import { artworkBehindSetup } from "@/lib/navigation/historyEntry";
import { forgetPlace } from "@/lib/navigation/keptPlace";
import {
  addingPath,
  curatorPath,
  detailPath,
  firstAddingPath,
  firstSetupPath,
  setupPath,
  wallPath,
} from "@/lib/navigation/routing";
import { SOURCES_PART } from "@/lib/navigation/setupPlace";
import SetupScreen, { FRAMES_PART, MODEL_PART } from "./SetupScreen";
import FirstSetupScreen from "./FirstSetupScreen";
import { forgetKept } from "@/features/adding/leaving/keptPicture";
import type { AddedPicture } from "@/features/adding/savingApi";
import { useFirstSetup } from "@/features/first-setup/useFirstSetup";
import CuratorPage from "@/features/curator/CuratorPage";
import type { CurateScope } from "@/features/curator/CurateAgainPanel";
import { forgetEveryDraft } from "@/features/edit/drafts/drafts";
import { useAdding } from "@/app/adding/useAdding";
import { isLanguage } from "@/lib/language/language";
import { messages } from "./language/messages";
import { useFirstVisit } from "./useFirstVisit";
import { useNavigation } from "./useNavigation";
import { WallWords } from "@/components/WallMessage";
import { useMessages } from "@/hooks/useMessages";
import { useFrames } from "@/hooks/useFrames";
import { useChosenRows } from "@/features/wall/hooks/useChosenRows";
import { useLights } from "@/features/wall/hooks/useLights";
import { canMove } from "@/features/detail/pageMove";
import { useRandomWork } from "@/features/random-work/useRandomWork";
import { initialFilters, type FilterState } from "@/lib/wallState";

export default function App() {
  const { back, menu, names, notFound } = useMessages(messages);
  const navigation = useNavigation();
  const { wall, changeFilters } = navigation;
  const { state, filters } = wall;
  const {
    detail,
    setup,
    curator,
    firstSetup,
    adding,
    addingInSetup,
    moved,
    chosen,
    trip,
    rearranging,
    finding,
  } = navigation.view;
  const firstTime = useFirstSetup();
  const { progress } = firstTime;
  const [chosenRows, chooseRows] = useChosenRows();
  // What the panel on the wall asks to curate again, while it is open.
  const [curatingAgain, setCuratingAgain] = useState<CurateScope | null>(null);
  const lights = useLights();
  const frames = useFrames();
  // The work that the last picture became, until the user goes on from its page.
  const [added, setAdded] = useState<AddedPicture | null>(null);
  const shownId = detail?.artworkId;
  useEffect(() => {
    setAdded((latest) => (latest?.artwork.id === shownId ? latest : null));
  }, [shownId]);
  const random = useRandomWork({
    filters,
    state,
    view: navigation.view,
    onOpen: navigation.openRandom,
    onNothingLeft: () => void wall.reload(),
    onChosen: (position) => {
      // Without motion there is no trip that would show the wall around it.
      if (canMove()) {
        wall.loadAhead(position);
      }
    },
  });

  const atWall =
    !detail &&
    !setup &&
    !curator &&
    !firstSetup &&
    !adding &&
    !trip &&
    !rearranging;
  useFirstVisit(firstTime, atWall, firstSetup, navigation.startFirstSetup);
  const {
    toAdd,
    addPicture,
    addPictureFrom,
    dropOnWall,
    stopped,
    hasDropped,
  } = useAdding(navigation, atWall, firstSetup);

  const openOnly = (chosen: Partial<FilterState>) =>
    navigation.openWall({ ...initialFilters, ...chosen });

  const artworkId = setup && artworkBehindSetup();
  const setupPage = setup && (
    <SetupScreen
      place={setup}
      ways={navigation.setupWays}
      arrived={navigation.arrived}
      frames={frames}
      back={
        artworkId === null
          ? adding
            ? {
                label: back.toPicture,
                href: addingInSetup
                  ? firstAddingPath(filters)
                  : addingPath(filters),
              }
            : { label: back.toWall, href: wallPath(filters) }
          : {
              // After a reload, the form is not there any more.
              label: navigation.view.editing
                ? back.toEditing
                : back.toArtwork,
              href: detailPath(artworkId, filters),
            }
      }
      onOpenCurator={
        // What waits behind Settings would be gone.
        artworkId === null && !adding ? navigation.openCuratorInPlace : null
      }
      onStartedOver={() => {
        forgetEveryDraft();
        forgetKept();
        forgetPlace();
        // Now, or the browser would ask about it when the page loads anew.
        flushSync(toAdd.letGo);
        navigation.loadAnew();
      }}
      onClose={navigation.closePage}
    />
  );
  if (setupPage && !detail && !adding) {
    return setupPage;
  }

  if (firstSetup) {
    return (
      <FirstSetupScreen
        setup={firstTime}
        frames={frames}
        onLater={navigation.closePage}
        onCurating={navigation.openCuratorInPlace}
        addInStep={addPictureFrom(navigation.openAddingInSetup)}
        addAtEnd={addPictureFrom(
          navigation.openAddingAfterSetup,
          firstTime.finish,
        )}
      />
    );
  }

  if (curator) {
    return (
      <CuratorPage
        back={{ label: back.toWall, href: wallPath(filters) }}
        onClose={navigation.closePage}
        onOpenModel={() => navigation.openSetupFromCurator(MODEL_PART)}
        onCurateAgain={() => {
          setCuratingAgain("everything");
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
          untranslated: (language) => {
            const only = {
              ...initialFilters,
              untranslated: isLanguage(language) ? language : null,
            };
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

  if (adding) {
    return (
      <>
        <AddingPages
          chosen={toAdd}
          stopped={stopped}
          hasDropped={hasDropped}
          frames={frames}
          filters={filters}
          snapshot={state.snapshot}
          wayOut={
            addingInSetup
              ? { to: "first-setup", href: firstSetupPath(filters) }
              : { to: "wall", href: wallPath(filters) }
          }
          covered={setup !== null}
          sourcesHref={setupPath(filters, { part: SOURCES_PART, level: null })}
          onOpenSources={() => navigation.openSetupFromAdding(SOURCES_PART)}
          onAdded={(picture) => {
            if (addingInSetup) {
              navigation.returnToFirstSetup();
              return;
            }
            setAdded(picture);
            navigation.openAdded(picture.artwork.id);
          }}
          onOpenWork={navigation.openAdded}
          onUncover={navigation.uncover}
          onClose={navigation.closePage}
        />
        {setupPage}
      </>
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
        glideRef={navigation.glideRef}
        trip={trip}
        keepArtUpRef={navigation.keepArtUpRef}
        rearranging={rearranging}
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
          name: names.curator,
          href: curatorPath(filters),
          onOpen: navigation.openCurator,
        }}
        finishLink={
          progress?.step && !progress.finished
            ? {
                name: menu.finishSetup,
                href: firstSetupPath(filters),
                onOpen: navigation.openFirstSetup,
              }
            : null
        }
        settingsLink={{
          name: names.settings,
          href: setupPath(filters),
          onOpen: navigation.openSetup,
        }}
        addPicture={addPicture}
        onDropPicture={dropOnWall}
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
          title={notFound.title}
          text={notFound.wrongAddress}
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
        added={added?.artwork.id === detail.artworkId ? added : null}
        addPicture={addPicture}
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
        onSetUpFrames={() => navigation.openSetupFromArtwork(FRAMES_PART)}
        covered={setup !== null}
        sourcesHref={setupPath(filters, { part: SOURCES_PART, level: null })}
        onOpenSources={() => navigation.openSetupFromArtwork(SOURCES_PART)}
      />
      {setupPage}
    </>
  );
}

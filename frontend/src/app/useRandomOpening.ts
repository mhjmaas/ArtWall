import type { Dispatch, RefObject, SetStateAction } from "react";
import { flushSync } from "react-dom";
import type { RandomChoice } from "@/lib/api";
import { canMove } from "@/features/detail/pageMove";
import { replaceArtwork } from "@/lib/navigation/historyEntry";
import {
  WALL,
  type RandomTrip,
  type View,
} from "@/lib/navigation/navigationView";
import { detailPath } from "@/lib/navigation/routing";
import type { ArtworkAnchor } from "@/lib/navigation/wallAnchor";
import type { SectionId } from "@/lib/wallGroups";
import { sectionAt } from "@/lib/wallPlaces";
import type { FilterState, WallState } from "@/lib/wallState";
import { useRandomTrip } from "./useRandomTrip";
import type { useWallReturn } from "./useWallReturn";

interface RandomOpeningOptions {
  view: View;
  setView: Dispatch<SetStateAction<View>>;
  state: WallState;
  filters: FilterState;
  anchorRef: RefObject<ArtworkAnchor | null>;
  wallReturn: ReturnType<typeof useWallReturn>;
  closeFilters: (after: () => void) => void;
  openFromWall: (
    artworkId: string,
    position: number,
    chosen: RandomChoice,
    atOnce?: boolean,
  ) => Promise<unknown>;
  showDetail: (
    artworkId: string,
    moved: boolean,
    chosen: RandomChoice,
    section: SectionId | undefined,
  ) => void;
  goOnTo: (
    artworkId: string,
    section: SectionId | undefined,
    chosen: RandomChoice,
  ) => void;
  /** The artwork is being left for a wall with other filters. */
  isLeaving: () => boolean;
}

/**
 * Open a random work, after a trip along the wall to where it hangs. Without motion,
 * or without a wall to travel along, it opens at once.
 */
export function useRandomOpening({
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
  isLeaving,
}: RandomOpeningOptions) {
  /** Open the work that the wall has come to. */
  const arrive = (
    { choice, fromDetail, hadFocus }: RandomTrip,
    atOnce: boolean,
  ) => {
    const { artwork, position } = choice;
    if (!fromDetail) {
      return openFromWall(artwork.id, position, choice, atOnce);
    }
    const open = () => {
      if (!trip.isUnderWay()) {
        return;
      }
      showDetail(artwork.id, true, choice, sectionAt(state, position));
      setView((latest) => ({ ...latest, randomFocused: hadFocus }));
    };
    return wallReturn.open(artwork.id, position, open, atOnce);
  };
  const trip = useRandomTrip(arrive);

  const openFromHere = (choice: RandomChoice) => {
    if (!canMove()) {
      void openFromWall(choice.artwork.id, choice.position, choice);
      return;
    }
    const onWall = {
      choice,
      from: anchorRef.current?.position ?? 0,
      fromDetail: false,
      hadFocus: false,
    };
    // At once, because the wall hangs anew when the filters close.
    flushSync(() => setView({ ...WALL, trip: onWall }));
    void trip.start(onWall);
  };

  const openFromDetail = (choice: RandomChoice) => {
    const { artwork, position } = choice;
    const section = sectionAt(state, position);
    const covered = view.setup !== null;
    const same = view.detail?.artworkId === artwork.id;
    const way = covered || same || !canMove() ? null : wallReturn.wayOut();
    if (!way) {
      goOnTo(artwork.id, section, choice);
      return;
    }
    const outside = {
      choice,
      from: way.anchor.position,
      fromDetail: true,
      hadFocus: document.activeElement instanceof HTMLButtonElement,
    };
    void trip.start(outside, () =>
      way.zoomOut(() => {
        if (!trip.isUnderWay()) {
          // Back was pressed just before the zoom started.
          return;
        }
        // The address goes ahead, so that reloading opens the work, and Back leaves
        // it for the wall.
        replaceArtwork(detailPath(artwork.id, filters), section);
        anchorRef.current = way.anchor;
        setView({ ...WALL, trip: outside });
      }),
    );
  };

  const openRandom = (choice: RandomChoice) => {
    // When editing, it was asked for before that, and would take the form away.
    if (view.editing || trip.isUnderWay() || isLeaving()) {
      return;
    }
    if (view.detail) {
      openFromDetail(choice);
    } else {
      closeFilters(() => openFromHere(choice));
    }
  };

  return { openRandom, glideRef: trip.glideRef, stopTrip: trip.stop };
}

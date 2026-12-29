import {
  useEffect,
  useRef,
  type Dispatch,
  type RefObject,
  type SetStateAction,
} from "react";
import { canMove } from "@/features/detail/pageMove";
import { skipZoom } from "@/features/detail/detailZoom";
import type { useWallData } from "@/features/wall/hooks/useWallData";
import type { KeepArtUp } from "@/features/wall/hooks/useRehang";
import { holdInput } from "@/features/wall/lib/holdInput";
import { pushEntry } from "@/lib/navigation/historyEntry";
import { WALL, type View } from "@/lib/navigation/navigationView";
import { wallPath } from "@/lib/navigation/routing";
import type { ArtworkAnchor } from "@/lib/navigation/wallAnchor";
import type { FilterState } from "@/lib/wallState";
import type { useWallReturn } from "./useWallReturn";

interface OtherWallOptions {
  view: View;
  setView: Dispatch<SetStateAction<View>>;
  wall: ReturnType<typeof useWallData>;
  anchorRef: RefObject<ArtworkAnchor | null>;
  wallReturn: ReturnType<typeof useWallReturn>;
}

/** The way from an artwork to a wall with other filters. */
interface Leaving {
  /** The user went elsewhere, so the wall stays as it is. */
  stopped: boolean;
  letGo: () => void;
}

/**
 * Leave a page for the start of a wall with other filters. From an artwork, it zooms
 * out to the wall that it hangs on, which then rearranges as it does for filters that
 * are picked there.
 */
export function useOtherWall({
  view,
  setView,
  wall,
  anchorRef,
  wallReturn,
}: OtherWallOptions) {
  const keepArtUpRef = useRef<KeepArtUp>(null);
  const leavingRef = useRef<Leaving | null>(null);

  const end = (leaving: Leaving) => {
    if (leavingRef.current === leaving) {
      leavingRef.current = null;
      leaving.letGo();
      delete document.documentElement.dataset.trip;
    }
  };

  /** Stay where the way is now, because the user went elsewhere. */
  const stop = () => {
    const leaving = leavingRef.current;
    if (leaving) {
      leaving.stopped = true;
      end(leaving);
      skipZoom();
    }
  };
  useEffect(() => stop, []);

  const openAtOnce = (next: FilterState) => {
    pushEntry({ anchor: null }, wallPath(next));
    wall.restart(next, null);
    setView(WALL);
  };

  const zoomOutFirst = async (
    next: FilterState,
    way: NonNullable<ReturnType<typeof wallReturn.wayOut>>,
  ) => {
    // A press on the way leaves out the rest of the zoom.
    const leaving: Leaving = {
      stopped: false,
      letGo: holdInput("pointerdown", skipZoom),
    };
    leavingRef.current = leaving;
    document.documentElement.dataset.trip = "";
    try {
      const zoom = way.zoomOut(() => {
        if (leaving.stopped) {
          // Back was pressed just before the zoom started.
          return;
        }
        // The address goes ahead, so that Back leads to the artwork.
        pushEntry({ anchor: null }, wallPath(next));
        anchorRef.current = way.anchor;
        setView({ ...WALL, rearranging: true });
      });
      // Until then the browser shows a picture of the frame, which has to stay.
      await zoom.finished;
      if (!leaving.stopped) {
        keepArtUpRef.current?.();
        wall.restart(next, null);
        setView((latest) => ({ ...latest, rearranging: false }));
      }
    } finally {
      end(leaving);
    }
  };

  const openWall = (next: FilterState) => {
    if (leavingRef.current) {
      return;
    }
    const way = canMove() ? wallReturn.wayOut() : null;
    const artworkId = view.detail?.artworkId;
    if (way) {
      void zoomOutFirst(next, way);
    } else if (artworkId) {
      // It does not hang on the wall behind it, but it does on the next one.
      wallReturn.leave(artworkId, () => openAtOnce(next));
    } else {
      wallReturn.closeUnplaced(() => openAtOnce(next));
    }
  };

  return {
    openWall,
    keepArtUpRef,
    stop,
    isUnderWay: () => leavingRef.current !== null,
  };
}

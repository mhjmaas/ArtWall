import {
  useEffect,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
  type RefObject,
} from "react";
import type { Artwork, RandomChoice } from "@/lib/api";
import type { Side } from "./DetailNavigation";
import { slideTo } from "./detailSlide";
import { usePageKeys } from "@/lib/keyboard";
import type { SectionId } from "@/lib/wallGroups";
import { positionOf } from "@/lib/wallPlaces";
import { artworkAt, type WallState } from "@/lib/wallState";

interface Place {
  artworkId: string;
  position: number;
}

interface DetailMovesOptions {
  artworkId: string;
  /** The section it was opened in, where it can hang in several. */
  section: SectionId | undefined;
  /** The artwork came after another one, and not from the wall or an address. */
  moved: boolean;
  /** What is known about it when it was chosen at random. */
  chosen: RandomChoice | null;
  state: WallState;
  /** A mat is being chosen, which neither a key nor a swipe ends. */
  sending: boolean;
  /** The details are being edited, so nothing goes on to another artwork. */
  editing: boolean;
  /** Takes the focus when what had it is gone. */
  mainRef: RefObject<HTMLElement | null>;
  onMove: (artworkId: string, position: number) => void;
  onShow: (start: number, end: number) => void;
}

/** Find the artworks around this one, and go on to them. */
export function useDetailMoves({
  artworkId,
  section,
  moved,
  chosen,
  state: { batches, sections, group, total },
  sending,
  editing,
  mainRef,
  onMove,
  onShow,
}: DetailMovesOptions) {
  // Null while the result set loads, and for an artwork outside of it.
  const position = useMemo(
    () =>
      positionOf(
        { batches, sections, group },
        { artworkId, section },
        chosen?.position,
      ),
    [batches, sections, group, artworkId, section, chosen],
  );
  // Where it was last, for when saved details take it out of the result set. The
  // works around it go on from there: the next one has taken its place.
  // State, set while rendering, because the batches no longer tell it once the
  // artwork has left them.
  const [lastPlace, setLastPlace] = useState<Place | null>(null);
  if (
    position !== null &&
    (lastPlace?.artworkId !== artworkId || lastPlace.position !== position)
  ) {
    setLastPlace({ artworkId, position });
  }
  const gap =
    position === null && lastPlace?.artworkId === artworkId
      ? lastPlace.position
      : null;
  const hungBeside = (distance: number): Artwork | undefined =>
    position === null ? undefined : artworkAt(batches, position + distance);
  /** Where the work on one side is, from a place, or from the gap of this one. */
  const besidePlace = (side: Side, from: number | null): number | null => {
    if (from !== null) {
      return from + (side === "previous" ? -1 : 1);
    }
    if (gap === null) {
      return null;
    }
    return side === "previous" ? gap - 1 : gap;
  };
  const at = (place: number | null) =>
    place === null ? undefined : artworkAt(batches, place);
  const neighbors = {
    previous: at(besidePlace("previous", position)),
    next: at(besidePlace("next", position)),
  };
  const isFirst = (position ?? gap) === 0;
  const isLast =
    position === null ? gap !== null && gap >= total : position === total - 1;

  useEffect(() => {
    if (position !== null) {
      onShow(position, position + 1);
    } else if (gap !== null) {
      onShow(Math.max(0, gap - 1), gap + 1);
    }
  }, [onShow, position, gap]);

  const hadFocusRef = useRef(false);
  const waitingForRef = useRef<Side | null>(null);
  // A step waits a frame before its slide starts, and a key may be pressed again
  // meanwhile. That step goes on from where the one before it is going.
  const headingRef = useRef<{ position: number } | null>(null);
  const beside = (side: Side) => {
    const from = headingRef.current?.position ?? position;
    const place = besidePlace(side, from);
    return { place, artwork: at(place) };
  };
  const move = (side: Side) => {
    const { place, artwork: neighbor } = beside(side);
    waitingForRef.current = null;
    if (neighbor && place !== null) {
      hadFocusRef.current = document.activeElement !== document.body;
      const heading = { position: place };
      headingRef.current = heading;
      slideTo(side, () => {
        if (headingRef.current === heading) {
          headingRef.current = null;
        }
        onMove(neighbor.id, place);
      });
    } else if (place !== null && place >= 0 && place < total) {
      // Go on once it has loaded, and ask again in case it failed to.
      waitingForRef.current = side;
      onShow(place, place + 1);
    }
  };
  useEffect(() => {
    if (editing) {
      waitingForRef.current = null;
    }
    const side = waitingForRef.current;
    if (side && beside(side).artwork) {
      move(side);
    }
  });
  useLayoutEffect(() => {
    // The same artwork may only have another Artwork ID.
    if (!moved || editing) {
      return;
    }
    window.scrollTo(0, 0);
    // What had the focus may have been about the artwork before.
    if (hadFocusRef.current && document.activeElement === document.body) {
      mainRef.current?.focus({ preventScroll: true });
    }
  }, [artworkId, moved]);

  const moveWithKey = (side: Side) => (event: KeyboardEvent) => {
    // Holding the key would race past artworks that nobody can see.
    if (!event.repeat) {
      move(side);
    }
  };
  const held = sending || editing;
  const swipe = (side: Side) => {
    if (!held) {
      move(side);
    }
  };
  usePageKeys(
    held
      ? {}
      : {
          ArrowLeft: moveWithKey("previous"),
          ArrowRight: moveWithKey("next"),
        },
  );

  return {
    position,
    /** Where it was before it left the result set, or null while it is in it. */
    gap,
    hungBeside,
    neighbors,
    isFirst,
    isLast,
    move,
    swipe,
  };
}

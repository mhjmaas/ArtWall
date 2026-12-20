import {
  useEffect,
  useLayoutEffect,
  useMemo,
  useRef,
  type RefObject,
} from "react";
import type { Artwork, RandomChoice } from "./api";
import type { Side } from "./DetailNavigation";
import { usePageKeys } from "./keyboard";
import { artworkAt, positionOf, type WallState } from "./wallState";

interface DetailMovesOptions {
  artworkId: string;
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
  onMove: (artworkId: string) => void;
  onShow: (start: number, end: number) => void;
}

/** Find the artworks around this one, and go on to them. */
export function useDetailMoves({
  artworkId,
  moved,
  chosen,
  state: { batches, total },
  sending,
  editing,
  mainRef,
  onMove,
  onShow,
}: DetailMovesOptions) {
  // Null while the result set loads, and for an artwork outside of it.
  const position = useMemo(
    () => positionOf(batches, artworkId, chosen?.position),
    [batches, artworkId, chosen],
  );
  const hungBeside = (distance: number): Artwork | undefined =>
    position === null ? undefined : artworkAt(batches, position + distance);
  const neighbors = { previous: hungBeside(-1), next: hungBeside(1) };
  const isFirst = position === 0;
  const isLast = position === total - 1;

  useEffect(() => {
    if (position !== null) {
      onShow(position, position + 1);
    }
  }, [onShow, position]);

  const hadFocusRef = useRef(false);
  const waitingForRef = useRef<Side | null>(null);
  const move = (side: Side) => {
    const neighbor = neighbors[side];
    const atEnd = side === "previous" ? isFirst : isLast;
    waitingForRef.current = null;
    if (neighbor) {
      hadFocusRef.current = document.activeElement !== document.body;
      onMove(neighbor.id);
    } else if (position !== null && !atEnd) {
      // Go on once it has loaded, and ask again in case it failed to.
      waitingForRef.current = side;
      onShow(position, position + 1);
    }
  };
  useEffect(() => {
    if (editing) {
      waitingForRef.current = null;
    }
    const side = waitingForRef.current;
    if (side && neighbors[side]) {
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

  return { position, hungBeside, neighbors, isFirst, isLast, move, swipe };
}

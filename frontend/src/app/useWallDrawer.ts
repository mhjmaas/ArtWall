import type { RefObject } from "react";
import { useFilterDrawer } from "@/features/filters/hooks/useFilterDrawer";
import { useLingering } from "@/features/wall/hooks/useLingering";
import { glideToNewPlaces } from "@/features/wall/lib/newPlacesMotion";
import { gliding } from "@/lib/motion";

interface WallDrawerState {
  /** The page with the wall and the drawer. */
  pageRef: RefObject<HTMLElement | null>;
  open: boolean;
  /** Whether there are words to look for. */
  hasWords: boolean;
  onOpen: (covering: boolean) => void;
  onClose: () => void;
}

/** The filter drawer, which pushes the art up as it comes and lets it down again as it
 * goes. */
export function useWallDrawer({
  pageRef,
  open,
  hasWords,
  onOpen,
  onClose,
}: WallDrawerState) {
  const glide = (change: () => void) =>
    glideToNewPlaces(pageRef.current, gliding("--duration-drawer"), change);
  const drawer = useFilterDrawer({
    open,
    hasWords,
    onOpen: (covering) => {
      // Every letter and every focus of the search field asks for it.
      if (!open) {
        glide(() => onOpen(covering));
      }
    },
    onClose: () => glide(onClose),
  });
  const closing = useLingering(open, drawer.drawerRef);
  return {
    ...drawer,
    closing,
    /** It covers the wall. */
    covering: open && drawer.sheet,
    /** The wall shows above it. */
    besideWall: open && !drawer.sheet,
  };
}

import { useRef, useState, type RefObject } from "react";
import { keepsStill } from "@/features/wall/lib/hangMotion";
import { holdInput } from "@/features/wall/lib/holdInput";
import type { WallGlide } from "./useWallGlide";
import { useWallFollow } from "./useWallFollow";
import type { WallScroll } from "./useWallScroll";

/** The ways that the wall map moves the wall. */
export interface MapWays {
  /** Go there at once, such as with a key. */
  jump: (position: number) => void;
  /** Glide along to there, for a press. */
  glide: (position: number) => void;
  /** Stay with a drag, which goes on to somewhere else all the time. */
  follow: (position: number) => void;
}

/**
 * Go back to the start of the wall, or to a place on the map. The wall glides along to it.
 * A click, Enter, Space, or Escape on the way goes there at once.
 */
export function useWallWays(
  scroll: WallScroll,
  glideRef: RefObject<WallGlide | null>,
  /** Load what hangs around a position, for when the wall gets there. */
  onAhead: (position: number) => void,
) {
  const [gliding, setGliding] = useState(false);
  const follower = useWallFollow(scroll);
  // Another press can start a glide before the last one has let go.
  const latestRef = useRef(0);

  const glideAlong = async (
    way: (glide: WallGlide) => Promise<void>,
    atOnce: () => void,
  ) => {
    follower.stop();
    const glide = glideRef.current;
    if (!glide || keepsStill()) {
      atOnce();
      return;
    }
    latestRef.current += 1;
    const number = latestRef.current;
    setGliding(true);
    // Only a click, or a tap on the wall would open the artwork that comes to hang there.
    const letGo = holdInput("click", glide.finish, ".wall-map");
    try {
      await way(glide);
    } finally {
      letGo();
      if (latestRef.current === number) {
        setGliding(false);
      }
    }
  };

  const map: MapWays = {
    jump: (position) => {
      follower.stop();
      glideRef.current?.stop();
      scroll.jumpTo(position);
    },
    glide: (position) => {
      onAhead(position);
      void glideAlong(
        (glide) => glide.glideAlong(position),
        () => scroll.jumpTo(position),
      );
    },
    follow: (position) => {
      glideRef.current?.stop();
      if (keepsStill()) {
        scroll.jumpTo(position);
      } else {
        follower.follow(position);
      }
    },
  };

  return {
    /** Nothing on the wall can be pressed until it stands still. */
    gliding,
    goHome: () =>
      void glideAlong(
        (glide) => glide.glideHome(),
        () => scroll.moveTo(0),
      ),
    map,
  };
}

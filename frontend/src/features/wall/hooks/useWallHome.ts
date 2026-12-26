import { useState, type RefObject } from "react";
import { keepsStill } from "@/features/wall/lib/hangMotion";
import { holdInput } from "@/features/wall/lib/holdInput";
import type { WallGlide } from "./useWallGlide";
import type { WallScroll } from "./useWallScroll";

/**
 * Go back to the start of the wall, which glides along to it. A click, Enter, Space, or
 * Escape on the way goes there at once.
 */
export function useWallHome(
  scroll: WallScroll,
  glideRef: RefObject<WallGlide | null>,
) {
  const [goingHome, setGoingHome] = useState(false);

  const goHome = async () => {
    const glide = glideRef.current;
    if (!glide || keepsStill()) {
      scroll.moveTo(0);
      return;
    }
    setGoingHome(true);
    // Only a click, or a tap on the wall would open the artwork that comes to hang there.
    const letGo = holdInput("click", glide.finish);
    try {
      await glide.glideHome();
    } finally {
      letGo();
      setGoingHome(false);
    }
  };

  return { goingHome, goHome: () => void goHome() };
}

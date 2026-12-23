import { useEffect, useRef } from "react";
import { skipZoom, type Zoom } from "@/features/detail/detailZoom";
import type { WallGlide } from "@/features/wall/hooks/useWallGlide";
import type { RandomTrip } from "@/lib/navigation/navigationView";

// These press a button, or leave something.
const SKIP_KEYS = new Set(["Enter", " ", "Escape"]);

interface Journey {
  /** The user does not want to watch the rest of it. */
  skipped: boolean;
  /** The user went elsewhere, so it does not arrive. */
  stopped: boolean;
  letGo: () => void;
}

/**
 * Travel along the wall to a random work: zoom out when another one was open, glide
 * to where it hangs, and zoom in on it. Pressing anything on the way goes straight to
 * the work.
 */
export function useRandomTrip(
  /** Open the work, without the zoom when the rest of the way is skipped. */
  arrive: (trip: RandomTrip, skipped: boolean) => Promise<unknown>,
) {
  const glideRef = useRef<WallGlide>(null);
  const journeyRef = useRef<Journey | null>(null);
  // The wall and what has loaded of it change on the way.
  const arriveRef = useRef(arrive);
  arriveRef.current = arrive;

  const end = (journey: Journey) => {
    if (journeyRef.current === journey) {
      journeyRef.current = null;
      // The wall is gone when the work has opened. If it is still there, it rests.
      glideRef.current?.stop();
      journey.letGo();
      delete document.documentElement.dataset.trip;
    }
  };

  const start = async (trip: RandomTrip, zoomOut?: () => Zoom) => {
    const journey: Journey = {
      skipped: false,
      stopped: false,
      letGo: holdInput(() => {
        journey.skipped = true;
        skipZoom();
        glideRef.current?.finish();
      }),
    };
    journeyRef.current = journey;
    document.documentElement.dataset.trip = "";
    try {
      const zoom = zoomOut?.();
      await zoom?.landed;
      if (!journey.skipped && !journey.stopped) {
        await glideRef.current?.glideTo(
          trip.choice.position,
          zoom?.finished,
        );
      }
      // The next zoom would cut this one short.
      await zoom?.finished;
      if (!journey.stopped) {
        await arriveRef.current(trip, journey.skipped);
      }
    } finally {
      end(journey);
    }
  };

  /** Stay where the trip is now, because the user went elsewhere. */
  const stop = () => {
    const journey = journeyRef.current;
    if (journey) {
      journey.stopped = true;
      end(journey);
    }
  };
  useEffect(() => stop, []);

  return {
    glideRef,
    start,
    stop,
    isUnderWay: () => journeyRef.current !== null,
  };
}

/**
 * Take what the user presses for the trip, and keep the wall from being scrolled
 * meanwhile. Returns a way to let go again.
 */
function holdInput(skip: () => void): () => void {
  const press = (event: PointerEvent) => {
    if (event.button === 0) {
      skip();
    }
  };
  const pressKey = (event: KeyboardEvent) => {
    const { key, repeat, altKey, ctrlKey, metaKey } = event;
    if (altKey || ctrlKey || metaKey || key === "Tab") {
      return;
    }
    event.preventDefault();
    event.stopPropagation();
    // The key that started the trip may still be down.
    if (SKIP_KEYS.has(key) && !repeat) {
      skip();
    }
  };
  const holdWheel = (event: WheelEvent) => {
    // With Control it zooms the page.
    if (!event.ctrlKey) {
      event.preventDefault();
      event.stopPropagation();
    }
  };
  window.addEventListener("pointerdown", press, { capture: true });
  window.addEventListener("keydown", pressKey, { capture: true });
  window.addEventListener("wheel", holdWheel, { capture: true, passive: false });
  return () => {
    window.removeEventListener("pointerdown", press, { capture: true });
    window.removeEventListener("keydown", pressKey, { capture: true });
    window.removeEventListener("wheel", holdWheel, { capture: true });
  };
}

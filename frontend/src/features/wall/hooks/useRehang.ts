import {
  useEffect,
  useImperativeHandle,
  useLayoutEffect,
  useRef,
  useState,
  type Ref,
  type RefObject,
} from "react";
import { fadeStandIns, rehang } from "@/features/wall/lib/rehangMotion";
import { standIn } from "@/features/wall/lib/standIns";

// A wall that takes longer to load leaves its place to the words about that.
const STANDING_MS = 700;

/** Keep the art up, right before a change that clears the wall. */
export type KeepArtUp = () => void;

export interface Rehang {
  /** Lies over the wall, for what stands in for it. */
  layerRef: RefObject<HTMLDivElement | null>;
  begin: KeepArtUp;
  /** What hung before stands in for the wall that loads. */
  standing: boolean;
}

/**
 * Rearrange the art when the wall hangs something else. The wall is empty while that
 * loads, so copies of the art stay up, and the new wall moves on from them.
 */
export function useRehang(
  scroller: HTMLElement | null,
  loading: boolean,
  /** Lets the page above do it for a change of its own. */
  ref: Ref<KeepArtUp>,
): Rehang {
  const layerRef = useRef<HTMLDivElement>(null);
  const scrollerRef = useRef(scroller);
  scrollerRef.current = scroller;
  const timerRef = useRef<number | undefined>(undefined);
  const [standing, setStanding] = useState(false);

  const begin = () => {
    if (layerRef.current && scrollerRef.current) {
      standIn(scrollerRef.current, layerRef.current);
    }
    setStanding(true);
    window.clearTimeout(timerRef.current);
    timerRef.current = window.setTimeout(() => {
      if (layerRef.current) {
        fadeStandIns(layerRef.current);
      }
      setStanding(false);
    }, STANDING_MS);
  };
  useImperativeHandle(ref, () => begin, []);
  useEffect(() => () => window.clearTimeout(timerRef.current), []);

  useLayoutEffect(() => {
    if (!standing || loading) {
      return;
    }
    // The wall finds its place in several steps, all before the next frame.
    const frame = requestAnimationFrame(() => {
      window.clearTimeout(timerRef.current);
      if (layerRef.current) {
        rehang(scrollerRef.current, layerRef.current);
      }
      setStanding(false);
    });
    return () => cancelAnimationFrame(frame);
  }, [standing, loading]);

  return { layerRef, begin, standing };
}

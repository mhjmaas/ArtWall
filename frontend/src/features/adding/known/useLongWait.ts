import { useEffect, useState } from "react";
import { milliseconds } from "@/lib/motion";

/** A shorter wait is not worth telling. */
const LONG_MS = 2_000;

/** Whether a wait is told, or its words are fading out. Null while nothing is told. */
export type LongWait = "told" | "ending" | null;

function fadingTime(): number {
  const style = getComputedStyle(document.documentElement);
  return milliseconds(style.getPropertyValue("--duration-ink"));
}

/** Tell a wait once it has become long, and let its words fade out when it is over. */
export function useLongWait(waits: boolean): LongWait {
  const [isTold, setIsTold] = useState(false);
  useEffect(() => {
    if (waits === isTold) {
      return;
    }
    const timer = window.setTimeout(
      () => setIsTold(waits),
      waits ? LONG_MS : fadingTime(),
    );
    return () => window.clearTimeout(timer);
  }, [waits, isTold]);
  if (!isTold) {
    return null;
  }
  return waits ? "told" : "ending";
}

import { useEffect, useState } from "react";

// Headings hang by their measured width, so both fonts and both of the bundled
// character sets have to be there first.
const FONTS = ['600 18px "Ysabeau"', '600 18px "Ysabeau Office"'];
const SAMPLE = "Aā";

let loaded = false;

/** Whether the wall's fonts are ready to measure, or have failed to load. */
export function useWallFonts(): boolean {
  const [ready, setReady] = useState(loaded);
  useEffect(() => {
    let mounted = true;
    const loading = FONTS.map((font) => document.fonts.load(font, SAMPLE));
    void Promise.allSettled(loading).then(() => {
      loaded = true;
      if (mounted) {
        setReady(true);
      }
    });
    return () => {
      mounted = false;
    };
  }, []);
  return ready;
}

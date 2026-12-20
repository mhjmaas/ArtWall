import { useEffect, useRef, useState } from "react";
import { useMediaQuery } from "@/hooks/useMediaQuery";

type Light = "daylight" | "evening";
export type LightChoice = Light | "device";

export interface Lights {
  choice: LightChoice;
  choose: (choice: LightChoice) => void;
}

// The script in index.html reads this too, to have the right light from the start.
const STORAGE_KEY = "artwall-lights";

// Reading or writing storage fails where a browser blocks it.
function storedChoice(): LightChoice {
  try {
    const stored = window.localStorage.getItem(STORAGE_KEY);
    return stored === "daylight" || stored === "evening" ? stored : "device";
  } catch {
    return "device";
  }
}

function store(choice: LightChoice): void {
  try {
    if (choice === "device") {
      window.localStorage.removeItem(STORAGE_KEY);
    } else {
      window.localStorage.setItem(STORAGE_KEY, choice);
    }
  } catch {
    // The choice then lasts until the page is closed.
  }
}

function setLight(light: Light): void {
  const root = document.documentElement;
  root.dataset.light = light;
  document
    .querySelector('meta[name="theme-color"]')
    ?.setAttribute(
      "content",
      getComputedStyle(root).getPropertyValue("--color-wall"),
    );
}

/**
 * Dim or brighten the room. The browser fades between two pictures of the screen,
 * so the wall is painted once, and art that is the same in both does not change.
 */
function fadeTo(light: Light): void {
  const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (still || typeof document.startViewTransition !== "function") {
    setLight(light);
    return;
  }
  document.startViewTransition(() => setLight(light)).ready.catch(() => {
    // Rejects when there is no fade, as in a hidden tab. The light changes anyway.
  });
}

/** The light of the app: the one chosen on this device, or else the device's own. */
export function useLights(): Lights {
  const [choice, setChoice] = useState(storedChoice);
  const deviceIsDark = useMediaQuery("(prefers-color-scheme: dark)");
  const deviceLight = deviceIsDark ? "evening" : "daylight";
  const light = choice === "device" ? deviceLight : choice;

  const shownRef = useRef(document.documentElement.dataset.light);
  useEffect(() => {
    if (shownRef.current !== light) {
      shownRef.current = light;
      fadeTo(light);
    }
  }, [light]);

  const choose = (chosen: LightChoice) => {
    setChoice(chosen);
    store(chosen);
  };
  return { choice, choose };
}

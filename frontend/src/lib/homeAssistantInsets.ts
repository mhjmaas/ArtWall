import { isRecord } from "@/lib/guards";
import {
  askForProperties,
  inHomeAssistant,
  propertiesFrom,
} from "@/lib/navigation/homeAssistantFrame";

const SIDES = ["top", "right", "bottom", "left"] as const;

/**
 * Keep clear of the edges of the screen, such as the bar at the bottom of an iPhone, by
 * as much as Home Assistant says.
 *
 * Artwall asks it to leave those edges to the frame (`handleSafeArea`). Otherwise it
 * keeps the frame clear of them with an empty bar, and Artwall leaves the same room
 * again inside. The browser's own `env()` does not do here: it can count for the whole
 * screen in a frame, also at a side where the sidebar or the header is.
 *
 * Artwall's pages do not keep clear of the top, so there the frame still does.
 */
export function followHomeAssistantInsets(): void {
  // Null as well when the page around the frame is from another address.
  const frame = window.frameElement as HTMLIFrameElement | null;
  if (!inHomeAssistant || frame === null) {
    return;
  }
  const page = document.documentElement;
  let top = "";
  const keepTopClear = () => {
    // The header of Home Assistant is above the frame, and is clear of it already.
    frame.style.paddingTop = frame.offsetTop > 0 ? "" : top;
  };
  window.addEventListener("message", (event) => {
    const insets = propertiesFrom(event)?.safeAreaInsets;
    // An older Home Assistant leaves the edges to the frame, and tells nothing.
    if (!isRecord(insets)) {
      return;
    }
    for (const side of SIDES) {
      const inset = insets[side];
      const room = typeof inset === "string" && inset !== "" ? inset : "0px";
      if (side === "top") {
        top = room;
        page.style.setProperty("--safe-top", "0px");
      } else {
        page.style.setProperty(`--safe-${side}`, room);
      }
    }
    keepTopClear();
  });
  // The header can come and go without a message, which changes the frame's height.
  window.addEventListener("resize", keepTopClear);
  whenEdgesChange(askForProperties);
  // Home Assistant may show another app in the same frame.
  window.addEventListener("pagehide", () => {
    frame.style.paddingTop = "";
  });
}

/**
 * Safari knows the edges only a moment after a page is there, and Home Assistant tells
 * them again only when the window changes its size. So an element that is as large as
 * the edges notices it. Each side counts differently, so that turning an iPhone over,
 * which swaps left and right, changes the size as well.
 */
function whenEdgesChange(changed: () => void): void {
  const edges = document.createElement("div");
  edges.ariaHidden = "true";
  edges.style.cssText = `
    position: fixed; top: 0; left: 0; visibility: hidden; pointer-events: none;
    width: calc(env(safe-area-inset-left, 0px) + 3 * env(safe-area-inset-right, 0px));
    height: calc(env(safe-area-inset-top, 0px) + 3 * env(safe-area-inset-bottom, 0px));
  `;
  document.body.append(edges);
  new ResizeObserver(changed).observe(edges);
}

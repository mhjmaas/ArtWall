import { inHomeAssistant } from "@/lib/navigation/homeAssistantFrame";

/**
 * Keep the page of Home Assistant as high as what the browser shows of it, while
 * Artwall is open in its frame there.
 *
 * That page is `100vh` high. In Safari on an iPad this is the height without the
 * toolbar, also while the toolbar is there, so the page scrolls and the ledge is partly
 * below the screen. The frame is as high as that page, so nothing inside the frame can
 * tell or change it.
 */
export function fitHomeAssistantToScreen(): void {
  // Null as well when the page around the frame is from another address.
  const page = window.frameElement?.ownerDocument.documentElement;
  // A height that somebody else gave it stays.
  if (!inHomeAssistant || !page || page.style.height !== "") {
    return;
  }
  const fit = () => {
    page.style.height = "100dvh";
  };
  fit();
  // Home Assistant removes the frame when the user opens something else there.
  window.addEventListener("pagehide", () => {
    page.style.height = "";
  });
  // The browser may show a page again without loading it.
  window.addEventListener("pageshow", fit);
}

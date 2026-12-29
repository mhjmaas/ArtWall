import { isRecord } from "@/lib/guards";
import { inHomeAssistant } from "@/lib/navigation/homeAssistantFrame";

/**
 * The language that Home Assistant itself is in, read from the page around Artwall, or
 * null when that cannot be read. That needs no permission, because Home Assistant serves
 * both pages from one address.
 *
 * The `lang` of that page is the language of the person who looks, which is another one.
 */
export function homeAssistantLanguage(): string | null {
  // Null as well when the page around the frame is from another address.
  const page = window.frameElement?.ownerDocument;
  if (!inHomeAssistant || !page) {
    return null;
  }
  const house: unknown = page.querySelector("home-assistant");
  const hass = isRecord(house) ? house.hass : null;
  const config = isRecord(hass) ? hass.config : null;
  const language = isRecord(config) ? config.language : null;
  return typeof language === "string" ? language : null;
}

/** What the page shows, and the part of the wall that belongs to it. */

import type { RandomChoice } from "@/lib/api";
import { savedAnchor, savedSection } from "./historyEntry";
import type { SectionId } from "@/lib/wallGroups";
import type { AppLocation, DetailLocation } from "./routing";
import type { SetupPlace } from "./setupPlace";
import type { ArtworkAnchor } from "./wallAnchor";
import { positionOf, type HungWall } from "@/lib/wallPlaces";

/** An open artwork, with the section it was opened in where it can hang in several. */
export interface OpenArtwork extends DetailLocation {
  section?: SectionId;
}

/** On the way to a random work, with the wall gliding along to it. */
export interface RandomTrip {
  choice: RandomChoice;
  /** The position on the wall where it started. */
  from: number;
  /** Another artwork was open, and the address is already that of the next one. */
  fromDetail: boolean;
  /** The button that started it had the focus, and gets it back. */
  hadFocus: boolean;
}

export interface View {
  /** Null when no artwork is open. */
  detail: OpenArtwork | null;
  /** Where Settings is open, over the artwork and its form when those are open too.
   * Null when it is closed. */
  setup: SetupPlace | null;
  /** The Curator's page is open. */
  curator: boolean;
  /** The first-time setup is open. */
  firstSetup: boolean;
  /** A picture is being added: one that was just chosen, or one that this browser keeps
   * from before. An address alone does not open it. */
  adding: boolean;
  /** It is added from the first-time setup, which shows again after it. */
  addingInSetup: boolean;
  /** The artwork came after another one, and not from the wall or an address. */
  moved: boolean;
  /** What is known about the artwork when it was chosen at random. */
  chosen: RandomChoice | null;
  /** The wall shows only until the random work that it glides to opens. */
  trip: RandomTrip | null;
  /** The wall shows after an artwork only until it hangs something else, and the address
   * is already that of the next wall. */
  rearranging: boolean;
  /** The artwork came after such a trip, and its button takes the focus. */
  randomFocused: boolean;
  /** The filters are open on the wall. */
  finding: boolean;
  /** The artwork's details are being edited. */
  editing: boolean;
}

export const WALL: View = {
  detail: null,
  setup: null,
  curator: false,
  firstSetup: false,
  adding: false,
  addingInSetup: false,
  moved: false,
  chosen: null,
  trip: null,
  rearranging: false,
  randomFocused: false,
  finding: false,
  editing: false,
};

/** Which page shows, by what is in front of the rest. */
export type Page =
  | "wall"
  | "artwork"
  | "setup"
  | "curator"
  | "first-setup"
  | "adding";

/** The page of a view, or of an address. */
export function pageOf({
  detail,
  setup,
  curator,
  firstSetup,
  adding,
}: Pick<
  View,
  "detail" | "setup" | "curator" | "firstSetup" | "adding"
>): Page {
  if (setup) {
    return "setup";
  }
  if (adding) {
    return "adding";
  }
  if (detail) {
    return "artwork";
  }
  return curator ? "curator" : firstSetup ? "first-setup" : "wall";
}

/** An artwork in the middle of the wall. Its position may not be known yet. */
export function centered(
  artworkId: string,
  position: number | null,
  section?: SectionId,
): ArtworkAnchor {
  return {
    artworkId,
    section,
    position: position ?? 0,
    fraction: 0.5,
    keptAt: 0.5,
  };
}

/** The part of the wall that belongs to an address. */
export function anchorFor(
  { detail }: AppLocation,
  wall: HungWall,
): ArtworkAnchor | null {
  if (!detail) {
    return savedAnchor();
  }
  const { artworkId } = detail;
  if (artworkId === null) {
    return null;
  }
  const section = savedSection();
  return centered(
    artworkId,
    positionOf(wall, { artworkId, section }),
    section,
  );
}

/** The artwork that the browser's address and history entry ask for. */
export function openedArtwork({ detail }: AppLocation): OpenArtwork | null {
  return detail && { ...detail, section: savedSection() };
}

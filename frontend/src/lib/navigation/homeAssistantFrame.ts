import { isRecord } from "@/lib/guards";
import { fromAddress, toAddress } from "./addressText";
import { PREFIX, withoutPrefix, withPrefix } from "./prefix";

/**
 * Home Assistant shows Artwall in a frame, and the browser shows the address of the
 * page around it. Artwall keeps its own address in there as well, so that a reload or
 * a shared link opens the same artwork, page, and filters. Home Assistant passes on
 * only the path, so the filters become a part of it: `/setup?sort=year` is
 * `/setup/~c29ydD15ZWFy` there.
 */

/** Null outside Home Assistant, also when only the frame itself is opened. */
const house = PREFIX !== "" && window.parent !== window ? window.parent : null;

/** Whether Artwall runs in its frame in Home Assistant. */
export const inHomeAssistant = house !== null;

/** An answer takes milliseconds; an old Home Assistant that never gives one should
 * not keep the page empty. */
const ANSWER_MS = 1500;
/** The two pages follow Back one after the other, in either order. */
const SETTLE_MS = 200;
/** How long Home Assistant may take to repeat an address that it was told. */
const REPEAT_MS = 2000;

/** Artwall's page in Home Assistant, which every address there starts with. */
let panel: string | null = null;
/** The last address there, and the ones it still may repeat, with when. */
let known: string | null = null;
const told = new Map<string, number>();

/** Render once Home Assistant has told which address it was opened at. */
export function whenAddressIsKnown(render: () => void): void {
  if (house === null) {
    render();
    return;
  }
  let rendered = false;
  const start = () => {
    if (!rendered) {
      rendered = true;
      render();
    }
  };
  window.addEventListener("message", (event) => {
    const route = routeFrom(event);
    if (route === null) {
      return;
    }
    const first = panel === null;
    panel = route.prefix;
    known = route.path;
    if (first && !rendered) {
      openAt(route.path);
    } else {
      window.setTimeout(() => follow(route.path), SETTLE_MS);
    }
    start();
  });
  window.addEventListener("popstate", () => {
    told.set(outsidePath(), Date.now());
    tellAddress();
  });
  askForProperties();
  window.setTimeout(start, ANSWER_MS);
}

/** Have the page around Artwall show where Artwall is now. */
export function tellAddress(): void {
  const path = outsidePath();
  if (house === null || panel === null || path === known) {
    return;
  }
  known = path;
  told.set(path, Date.now());
  house.postMessage(
    {
      type: "home-assistant/navigate",
      path: panel + path,
      // Artwall's own history has an entry for it already.
      options: { replace: true },
    },
    window.location.origin,
  );
}

/** Open what the address asks for, in a frame that has just been made. */
function openAt(path: string): void {
  const fresh =
    window.history.state === null &&
    withoutPrefix(window.location.pathname) === "/" &&
    window.location.search === "";
  if (fresh && path !== outsidePath()) {
    window.history.replaceState(null, "", insideAddress(path));
  }
  tellAddress();
}

/** Go where the user went in Home Assistant itself, such as with its sidebar. */
function follow(path: string): void {
  const recently = Date.now() - REPEAT_MS;
  for (const [address, time] of told) {
    if (time < recently) {
      told.delete(address);
    }
  }
  if (path !== known || path === outsidePath()) {
    return;
  }
  if (told.has(path)) {
    // It repeats an older address, which arrives after a newer one when the user goes
    // back and forward quickly. It would stay there, and a reload would open it.
    tellAddress();
    return;
  }
  // Loading it anew has the browser ask first when there are unsaved changes.
  // The new page opens what the address asks for, because it starts at the wall.
  window.location.replace(withPrefix("/"));
}

/** Have Home Assistant tell now, and whenever something changes, what it knows. */
export function askForProperties(): void {
  house?.postMessage(
    // homeAssistantInsets.ts keeps clear of the edges of the screen.
    { type: "home-assistant/subscribe-properties", handleSafeArea: true },
    window.location.origin,
  );
}

/** What Home Assistant tells the frame, when this message is from there. */
export function propertiesFrom(
  event: MessageEvent,
): Record<string, unknown> | null {
  const message: unknown = event.data;
  return house !== null &&
    event.source === house &&
    event.origin === window.location.origin &&
    isRecord(message) &&
    message.type === "home-assistant/properties"
    ? message
    : null;
}

function routeFrom(
  event: MessageEvent,
): { prefix: string; path: string } | null {
  const route = propertiesFrom(event)?.route;
  if (!isRecord(route)) {
    return null;
  }
  const { prefix, path } = route;
  return typeof prefix === "string" && typeof path === "string"
    ? { prefix, path: path === "/" ? "" : path }
    : null;
}

/** Artwall's address, as a path below its page in Home Assistant. */
function outsidePath(): string {
  const { pathname, search } = window.location;
  const path = withoutPrefix(pathname).replace(/\/$/, "");
  return search.length > 1 ? `${path}/${toAddress(search.slice(1))}` : path;
}

function insideAddress(path: string): string {
  const end = path.lastIndexOf("/");
  const last = fromAddress(path.slice(end + 1));
  // An artwork's ID looks the same, but is the second part of its address.
  const isSearch = last !== null && path.slice(0, end) !== "/artwork";
  const inside = isSearch ? path.slice(0, end) : path;
  return withPrefix((inside || "/") + (isSearch ? `?${last}` : ""));
}

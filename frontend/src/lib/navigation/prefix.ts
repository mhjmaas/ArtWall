import { toAddress } from "./addressText";

/**
 * What comes before every address of Artwall. By itself there is nothing, and as an
 * app of Home Assistant it is a path that Home Assistant gives. All code writes and
 * reads addresses without it, and only what hands one to the browser adds it.
 */

/** The server fills it in, in index.html. */
export const PREFIX =
  document.querySelector<HTMLMetaElement>('meta[name="artwall-prefix"]')
    ?.content ?? "";

/** Whether Artwall is an app of Home Assistant, which alone gives a prefix. */
export const isHomeAssistantApp = PREFIX !== "";

/** The address for the browser: a request, a picture, a link, or a page. */
export function withPrefix(path: string): string {
  return PREFIX + path;
}

/**
 * The address of a request. Home Assistant refuses a query that looks like an attack
 * to it, such as a search for "concat (1962)", so the query travels packed there. The
 * server unpacks it (backend/src/artwall/shell/gateway.py).
 */
export function requestAddress(path: string): string {
  const [pathname, query] = path.split("?", 2);
  return PREFIX && query
    ? withPrefix(`${pathname}?packed=${toAddress(query)}`)
    : withPrefix(path);
}

/** The path as Artwall knows it, from the one that the browser has. */
export function withoutPrefix(pathname: string): string {
  return pathname.startsWith(`${PREFIX}/`)
    ? pathname.slice(PREFIX.length)
    : pathname;
}

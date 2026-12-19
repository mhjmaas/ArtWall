import type { MouseEvent } from "react";

const DETAIL_PREFIX = "/artwork/";
const INVALID_DETAIL_MESSAGE = "This artwork detail URL is invalid.";

export interface DetailLocation {
  artworkId: string | null;
  error: string | null;
}

export function detailPath(artworkId: string): string {
  return `${DETAIL_PREFIX}${encodeURIComponent(artworkId)}`;
}

export function detailLocationFromPath(pathname: string): DetailLocation {
  if (!pathname.startsWith(DETAIL_PREFIX)) {
    return { artworkId: null, error: null };
  }

  const encodedId = pathname.slice(DETAIL_PREFIX.length);
  if (!encodedId) {
    return { artworkId: null, error: INVALID_DETAIL_MESSAGE };
  }

  try {
    return { artworkId: decodeURIComponent(encodedId), error: null };
  } catch {
    return { artworkId: null, error: INVALID_DETAIL_MESSAGE };
  }
}

export function isPlainLeftClick(event: MouseEvent<HTMLAnchorElement>): boolean {
  return (
    event.button === 0 &&
    !event.metaKey &&
    !event.ctrlKey &&
    !event.shiftKey &&
    !event.altKey
  );
}

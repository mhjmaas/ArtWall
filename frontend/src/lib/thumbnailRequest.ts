import { withPrefix } from "./navigation/prefix";

const LOADING_TIMEOUT_MS = 60_000;

/** A picture that the page has, under an address of its own until that is revoked. */
export interface LoadedPicture {
  url: string;
  /** Keeps the decoded picture ready for the next place that shows it. */
  image: HTMLImageElement;
  decodedBytes: number;
}

function decodeImage(url: string): Promise<HTMLImageElement> {
  return new Promise((resolve, reject) => {
    const image = new Image();
    image.onload = () => resolve(image);
    image.onerror = () => reject(new Error("Thumbnail could not be decoded"));
    image.src = url;
  });
}

/** Load a thumbnail from the server, and from nowhere else. */
export async function requestThumbnail(address: string): Promise<LoadedPicture> {
  const { origin, pathname, search } = new URL(address, window.location.origin);
  if (
    origin !== window.location.origin ||
    pathname !== "/api/art/thumbnail"
  ) {
    throw new Error("Invalid thumbnail URL");
  }
  const response = await fetch(withPrefix(`/api/art/thumbnail${search}`), {
    signal: AbortSignal.timeout(LOADING_TIMEOUT_MS),
  });
  if (!response.ok) {
    throw new Error(`Thumbnail request failed (${response.status})`);
  }
  const url = URL.createObjectURL(await response.blob());
  try {
    const image = await decodeImage(url);
    return {
      url,
      image,
      decodedBytes: Math.max(1, image.naturalWidth * image.naturalHeight * 4),
    };
  } catch (error) {
    URL.revokeObjectURL(url);
    throw error;
  }
}

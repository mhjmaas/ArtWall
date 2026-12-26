import type { ShownPicture } from "@/features/adding/pictureToAdd";
import type { Size } from "@/features/adding/crop/geometry";

/**
 * Load a picture until it can be drawn at once. Fails when the browser cannot show it.
 * Its size is told as soon as the browser has read that, which can be long before.
 */
export function loadPicture(
  src: string,
  isPreview: boolean,
  onSize: (size: Size) => void,
): Promise<ShownPicture> {
  const image = new Image();
  let looking = 0;
  // No event tells it.
  const lookForSize = () => {
    if (image.naturalWidth > 0 && image.naturalHeight > 0) {
      onSize({ width: image.naturalWidth, height: image.naturalHeight });
    } else {
      looking = requestAnimationFrame(lookForSize);
    }
  };
  const loaded = new Promise<void>((resolve, reject) => {
    image.onload = () => resolve();
    image.onerror = () => reject(new Error("This picture cannot be shown"));
  });
  image.src = src;
  lookForSize();
  return loaded
    .finally(() => cancelAnimationFrame(looking))
    .then(async () => {
      const size = { width: image.naturalWidth, height: image.naturalHeight };
      onSize(size);
      // Some browsers refuse this for a picture that they do show.
      await image.decode().catch(() => undefined);
      return { src, ...size, isPreview };
    });
}

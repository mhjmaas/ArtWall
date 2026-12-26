import type { Size } from "@/features/adding/crop/geometry";

const WIDTH = 256;
const HEIGHT = 257;
const ORIENTATION = 274;
const SHORT = 3;
const LONG = 4;
const ENTRY_BYTES = 12;

const read = async (file: Blob, from: number, bytes: number) =>
  new DataView(await file.slice(from, from + bytes).arrayBuffer());

/**
 * Read how large a TIFF is as it is seen, for the browsers that cannot show one. Null
 * when it does not tell, such as for a BigTIFF. The server tells later in any case.
 */
export async function tiffSize(file: Blob): Promise<Size | null> {
  try {
    const start = await read(file, 0, 8);
    const isLittle = start.getUint16(0) === 0x4949; // "II"
    if (start.getUint16(2, isLittle) !== 42) {
      return null;
    }
    const at = start.getUint32(4, isLittle);
    const count = (await read(file, at, 2)).getUint16(0, isLittle);
    const entries = await read(file, at + 2, count * ENTRY_BYTES);
    const told = new Map<number, number>();
    for (let entry = 0; entry < entries.byteLength; entry += ENTRY_BYTES) {
      const type = entries.getUint16(entry + 2, isLittle);
      if (type === SHORT || type === LONG) {
        told.set(
          entries.getUint16(entry, isLittle),
          type === SHORT
            ? entries.getUint16(entry + 8, isLittle)
            : entries.getUint32(entry + 8, isLittle),
        );
      }
    }
    const [width, height] = [told.get(WIDTH), told.get(HEIGHT)];
    if (!width || !height) {
      return null;
    }
    const isOnItsSide = (told.get(ORIENTATION) ?? 1) >= 5;
    return isOnItsSide
      ? { width: height, height: width }
      : { width, height };
  } catch {
    // It ends too early, which the server tells about.
    return null;
  }
}

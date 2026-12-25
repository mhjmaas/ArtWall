/** Formats that the page has to know of before the server tells. */
export type EarlyFormat = "TIFF" | "HEIC" | "AVIF";

const TIFF_STARTS = ["II*\0", "II+\0", "MM\0*", "MM\0+"];
const AVIF_BRANDS = ["avif", "avis"];
const HEIC_BRANDS = [
  "heic",
  "heix",
  "heim",
  "heis",
  "hevc",
  "hevx",
  "mif1",
  "msf1",
];

/**
 * Tell a few formats by what is in a file, because its name can be wrong. Everything
 * else is left to the server, which looks for the same in
 * backend/src/artwall/adding/reading.py.
 */
export async function earlyFormat(file: File): Promise<EarlyFormat | null> {
  const bytes = new Uint8Array(await file.slice(0, 64).arrayBuffer());
  const start = Array.from(bytes, (byte) => String.fromCharCode(byte)).join("");
  if (TIFF_STARTS.includes(start.slice(0, 4))) {
    return "TIFF";
  }
  if (start.slice(4, 8) !== "ftyp") {
    return null;
  }
  const length = new DataView(bytes.buffer).getUint32(0);
  // The main brand, its version, and then the others that it goes by.
  const brands = [start.slice(8, 12)];
  for (let at = 16; at < Math.min(length, start.length); at += 4) {
    brands.push(start.slice(at, at + 4));
  }
  if (brands.some((brand) => AVIF_BRANDS.includes(brand))) {
    return "AVIF";
  }
  return brands.some((brand) => HEIC_BRANDS.includes(brand)) ? "HEIC" : null;
}

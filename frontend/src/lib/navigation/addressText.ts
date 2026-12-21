/**
 * How an ID or a name travels in an address, in letters that no proxy reads as
 * something else. backend/src/artwall/core/addresses.py tells why, and does the same.
 */

const MARK = "~";
const ADDRESS = /^~[A-Za-z0-9_-]+$/;

export function toAddress(text: string): string {
  const bytes = new TextEncoder().encode(text);
  const letters = Array.from(bytes, (byte) => String.fromCharCode(byte)).join(
    "",
  );
  const encoded = btoa(letters)
    .replaceAll("+", "-")
    .replaceAll("/", "_")
    .replace(/=+$/, "");
  return MARK + encoded;
}

/** Read what toAddress wrote. Null when it is something else. */
export function fromAddress(address: string): string | null {
  if (!ADDRESS.test(address)) {
    return null;
  }
  try {
    const letters = atob(
      address.slice(MARK.length).replaceAll("-", "+").replaceAll("_", "/"),
    );
    const bytes = Uint8Array.from(letters, (letter) => letter.charCodeAt(0));
    return new TextDecoder("utf-8", { fatal: true }).decode(bytes);
  } catch {
    return null;
  }
}

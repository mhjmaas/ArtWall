/** A share as a whole percentage, which is only 100 when all of it is sent. */
export const percentOf = (share: number) => Math.floor(share * 100);

/** What tells a screen reader how much of the picture is sent. */
export function sendingProgress(sent: number) {
  return {
    role: "progressbar",
    "aria-label": "Sending your picture",
    "aria-valuenow": percentOf(sent),
    "aria-valuemin": 0,
    "aria-valuemax": 100,
  } as const;
}

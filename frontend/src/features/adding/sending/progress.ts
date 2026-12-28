/** A share as a whole percentage, which is only 100 when all of it is sent. */
export const percentOf = (share: number) => Math.floor(share * 100);

/** What tells a screen reader how much of the picture is sent, with its name. */
export function sendingProgress(name: string, sent: number) {
  return {
    role: "progressbar",
    "aria-label": name,
    "aria-valuenow": percentOf(sent),
    "aria-valuemin": 0,
    "aria-valuemax": 100,
  } as const;
}

/** Emptying what Artwall keeps, so that it starts as if it was just installed. */

import { requestResponse } from "@/lib/api";

/** Settled once everything is empty; the art is scanned after that. */
export async function requestStartOver(settingsToo: boolean): Promise<void> {
  await requestResponse("/api/start-over", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ settings_too: settingsToo }),
  });
}

import { english } from "@/lib/language/writing";

const { counted } = english;

/** What the wall says where no art hangs, and beside the ledge while it does. */
export const en = {
  unreachable: {
    title: "Artwall cannot be reached",
    sentence: "Artwall cannot be reached.",
    advice:
      "Check that it is running and that this device is on your network. The wall comes back by itself.",
  },
  loading: "Loading artwork…",
  notLoaded: {
    title: "The wall could not be loaded",
    catalog: (why: string) => `The catalog could not be loaded. ${why}`,
    more: (why: string) => `More artwork could not be loaded. ${why}`,
  },
  noMatch: {
    title: "Nothing here matches all of that",
    advice:
      "Remove a filter, or try fewer words. Every filter you add narrows the wall.",
    clear: "Clear search and filters",
  },
  firstScan: {
    title: "Hanging your art",
    text: "Artwall is looking through your art folder. The first time can take a while.",
  },
  arriving: {
    title: "Your art is arriving",
    text: "It hangs here once the changes in your art folder are complete.",
  },
  empty: {
    title: "This wall is still empty",
    advice:
      "Add your first picture here, or copy art into your art folder. Artwall notices that by itself.",
  },
  addPicture: "Add a picture",
  rescan: "Rescan art",
  scan: {
    notScanned: "Your art could not be scanned",
    notStarted:
      "Artwall cannot be reached, so the scan may not have started.",
    notCompleted: (why: string) => `The scan could not be completed. ${why}`,
    soFar: (works: number) =>
      `${counted(works, { one: "work", other: "works" })} so far`,
    completed: (works: number) =>
      `Scan complete — ${counted(works, { one: "artwork", other: "artworks" })}`,
    steps: {
      loading: "Loading catalog…",
      ready: "Catalog ready",
      changing:
        "Changes found in your art folder. The wall follows once they are complete.",
      queued: "Changes detected — scan queued…",
      scanning: "Scanning art root…",
      failed: "Scan failed",
      unreachable: "Artwall cannot be reached",
    },
  },
};

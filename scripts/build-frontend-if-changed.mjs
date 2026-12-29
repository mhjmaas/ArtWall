// Builds the frontend only when something it is built from is newer than the last
// build, so that the browser tests do not wait for a build that changes nothing.
//
// A folder counts as well as a file, because removing or renaming a file changes
// the time of its folder. A failed build leaves its sources newer than the last
// good one, so the next run tries again.

import { spawnSync } from "node:child_process";
import { readdirSync, statSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const root = dirname(dirname(fileURLToPath(import.meta.url)));
const built = join(root, "backend", "src", "artwall", "static", "index.en.html");
const sources = [
  join(root, "frontend"),
  join(root, "pnpm-lock.yaml"),
  // The frontend has words for every code of the server.
  join(root, "backend", "src", "artwall", "core", "codes.json"),
];

function newest(path) {
  const stat = statSync(path, { throwIfNoEntry: false });
  if (!stat) return 0;
  if (!stat.isDirectory()) return stat.mtimeMs;
  let latest = stat.mtimeMs;
  for (const entry of readdirSync(path)) {
    if (entry === "node_modules") continue;
    latest = Math.max(latest, newest(join(path, entry)));
  }
  return latest;
}

const builtAt = statSync(built, { throwIfNoEntry: false })?.mtimeMs ?? 0;
const changedAt = Math.max(...sources.map(newest));

if (builtAt > changedAt) {
  console.log("The frontend has not changed since its last build.");
} else {
  const result = spawnSync("pnpm", ["--dir", "frontend", "build"], {
    cwd: root,
    stdio: "inherit",
  });
  process.exit(result.status ?? 1);
}

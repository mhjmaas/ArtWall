// Runs modules of the frontend in Node, as Vite builds them, without a page.

import { mkdtempSync, rmSync } from "node:fs";
import { createRequire } from "node:module";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

export const frontend = join(
  dirname(dirname(fileURLToPath(import.meta.url))),
  "frontend",
);

/** Loads a package that the frontend has, which this folder has not. */
export const installed = createRequire(join(frontend, "package.json"));

/** Return what a function returns that gets load("/src/…") for a module. */
export async function withFrontend(run) {
  const { createServer } = await import(
    pathToFileURL(installed.resolve("vite")).href
  );
  // Two that fill the same cache at once get in each other's way, and a development
  // server that runs keeps the one it has.
  const cacheDir = mkdtempSync(join(tmpdir(), "artwall-modules-"));
  try {
    const server = await createServer({
      root: frontend,
      cacheDir,
      server: { middlewareMode: true, hmr: false, ws: false, watch: null },
      optimizeDeps: { noDiscovery: true },
      appType: "custom",
      logLevel: "error",
    });
    try {
      return await run((path) => server.ssrLoadModule(path));
    } finally {
      await server.close();
    }
  } finally {
    rmSync(cacheDir, { recursive: true, force: true });
  }
}

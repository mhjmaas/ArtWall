"""Running a module of the frontend that has no React in Node, as Vite builds it, for
what no page shows by itself."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

FRONTEND = Path(__file__).parents[2] / "frontend"

RUN = """
import { createServer } from "vite";
const server = await createServer({
  server: { middlewareMode: true, hmr: false, ws: false, watch: null },
  optimizeDeps: { noDiscovery: true },
  appType: "custom",
  logLevel: "error",
});
try {
  const load = (path) => server.ssrLoadModule(path);
  const answer = await (async () => { %s })();
  console.log(JSON.stringify(answer));
} finally {
  await server.close();
}
"""


def run_in_frontend(script: str) -> Any:
    """Run the body of a function in JavaScript, which can load("/src/…") a module, and
    return what it returns."""
    ran = subprocess.run(
        ["node", "--input-type=module", "--eval", RUN % script],
        cwd=FRONTEND,
        capture_output=True,
        text=True,
        timeout=50,
        check=False,
    )
    assert ran.returncode == 0, ran.stderr
    return json.loads(ran.stdout)

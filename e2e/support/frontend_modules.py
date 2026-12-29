"""Running a module of the frontend that has no React in Node, as Vite builds it, for
what no page shows by itself."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

MODULES = Path(__file__).parents[2] / "scripts" / "frontend-modules.mjs"

RUN = """
const { withFrontend } = await import(%s);
const answer = await withFrontend(async (load) => { %s });
console.log(JSON.stringify(answer));
"""


def run_in_frontend(script: str) -> Any:
    """Run the body of a function in JavaScript, which can load("/src/…") a module, and
    return what it returns."""
    code = RUN % (json.dumps(MODULES.as_uri()), script)
    ran = subprocess.run(
        ["node", "--input-type=module", "--eval", code],
        capture_output=True,
        text=True,
        timeout=50,
        check=False,
    )
    assert ran.returncode == 0, ran.stderr
    return json.loads(ran.stdout)

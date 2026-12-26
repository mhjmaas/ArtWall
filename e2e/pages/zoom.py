"""Browser test helpers for the zoom between the wall and what hangs in front of it."""

from __future__ import annotations

from collections.abc import Callable

from playwright.sync_api import Page

# Notes every part of the zoom that moves, until the zoom is over.
WATCH_ZOOM = """() => {
    const seen = new Set();
    window.zoomSeen = new Promise((resolve) => {
        const look = () => {
            const zooming = document.documentElement.dataset.zoom !== undefined;
            // The slide to another artwork may still be going on before the zoom.
            for (const motion of zooming ? document.getAnimations() : []) {
                const part = motion.effect?.pseudoElement;
                if (part?.startsWith('::view-transition')) {
                    seen.add(`${part} ${motion.animationName ?? 'camera'}`);
                }
            }
            if (seen.size > 0 && !zooming) {
                resolve([...seen]);
            } else {
                requestAnimationFrame(look);
            }
        };
        requestAnimationFrame(look);
    });
}"""


def watched_zoom(page: Page, action: Callable[[], object]) -> set[str]:
    """Do something and tell which parts of the zoom that follows moved, and how."""
    page.evaluate(WATCH_ZOOM)
    action()
    seen: list[str] = page.evaluate("window.zoomSeen")
    return set(seen)


def moved(seen: set[str], part: str) -> set[str]:
    """How one part of the zoom moved, by the names of its motions."""
    return {entry.split(" ", 1)[1] for entry in seen if entry.startswith(part + " ")}

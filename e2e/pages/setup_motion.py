"""Browser test helpers for the motion between the parts of Settings."""

from __future__ import annotations

from typing import Any

from playwright.sync_api import Page

from pages.setup import parts_menu, title

# Stops every motion where it starts, to look at it for as long as that takes, and
# notes them.
FROZEN = """
    const animate = Element.prototype.animate;
    Element.prototype.animate = function (...options) {
        const motion = animate.apply(this, options);
        motion.pause();
        return motion;
    };
    addEventListener('DOMContentLoaded', () => document.head.append(
        Object.assign(document.createElement('style'), {
            textContent: '.setup-words, .setup-up {animation-play-state: paused}',
        })));
"""


def frozen(page: Page) -> dict[str, Any]:
    """Return how far the words are from their place at the start of their motion, and
    what else moves."""
    found: dict[str, Any] = page.evaluate(
        """() => {
            const words = document.querySelector('.setup-card .setup-words')
                ?? document.querySelector('.setup-words');
            const { translate, opacity } = getComputedStyle(words);
            return {
                way: translate, opacity,
                times: Object.fromEntries(document.getAnimations()
                    .filter((one) => one.playState === 'paused')
                    .map(({ effect }) => [
                        effect.pseudoElement ? 'ink' : effect.target.classList[0],
                        effect.getTiming().duration,
                    ])),
            };
        }"""
    )
    return found


def moving_page(page: Page) -> None:
    """Load the page anew, with motion that stops where it starts."""
    page.add_init_script(FROZEN)
    page.reload(wait_until="domcontentloaded")
    title(page).or_(parts_menu(page)).first.wait_for()


def note_glides(page: Page) -> None:
    """Note from here on between which heights the card glides."""
    page.evaluate(
        """() => {
            window.glides = [];
            const animate = Element.prototype.animate;
            Element.prototype.animate = function (frames, options) {
                if (this.matches('.setup-card')) {
                    glides.push(frames.map(({ height }) => parseInt(height)));
                }
                return animate.call(this, frames, options);
            };
        }"""
    )


def glides(page: Page) -> list[list[int]]:
    """Return where each glide of the card started and where it was to end."""
    found: list[list[int]] = page.evaluate("glides")
    return found


def card_height(page: Page) -> int:
    """Return how high the card is now."""
    height: int = page.evaluate("document.querySelector('.setup-card').offsetHeight")
    return height

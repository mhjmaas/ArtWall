"""Browser test helpers for the motion between the parts of Settings, and between the
steps of the first-time setup."""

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
            textContent: '.card-words, .first-setup-say {animation-play-state: paused}',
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
                    .map((one) => {
                        const { target, pseudoElement } = one.effect;
                        const name = target.classList[0];
                        const drawn = { 'setup-card': 'surface', 'setup-words': 'clip' };
                        return [
                            one instanceof CSSAnimation ? name
                                : drawn[name] ?? (pseudoElement ? 'ink' : name),
                            one.effect.getTiming().duration,
                        ];
                    })),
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
    """Note from here on between which heights the surface of the card glides."""
    page.evaluate(
        """() => {
            window.glides = [];
            const animate = Element.prototype.animate;
            Element.prototype.animate = function (frames, options) {
                if (this.matches('.setup-card')) {
                    const { height } = this.getBoundingClientRect();
                    glides.push(frames.bottom.map(
                        (way) => Math.round(height - parseFloat(way))));
                }
                return animate.call(this, frames, options);
            };
        }"""
    )


def glides(page: Page) -> list[list[int]]:
    """Return at which height each glide started and at which it was to end."""
    found: list[list[int]] = page.evaluate("glides")
    return found


def card_height(page: Page) -> int:
    """Return how high the card is now."""
    height: int = page.evaluate("document.querySelector('.setup-card').offsetHeight")
    return height


def drawn_ends(page: Page) -> dict[str, float]:
    """Return where the card ends, and where what is drawn of it does right now: its
    surface, its foot, and its words, which end where the foot starts."""
    found: dict[str, float] = page.evaluate(
        """() => {
            const card = document.querySelector('.setup-card');
            const words = card.querySelector('.setup-words');
            const foot = card.querySelector('.card-foot').getBoundingClientRect();
            const end = (one) => one.getBoundingClientRect().bottom;
            const { bottom } = getComputedStyle(card, '::before');
            const [, , hidden] = getComputedStyle(words).clipPath.match(/-?[\\d.]+/g);
            return {
                card: end(card),
                surface: end(card) - parseFloat(bottom),
                foot: foot.bottom,
                foot_start: foot.top,
                words: end(words) - parseFloat(hidden),
            };
        }"""
    )
    return found


def step_ends(page: Page) -> dict[str, float]:
    """Return where the card of a step of the first-time setup is, and where what is
    drawn of it is in the next frame: its surface, its foot, and its heading.

    When what the card shows changes its height, its glide only follows that in the
    page's own ResizeObserver, just before the page draws. One that is made later is
    told after it, so this never sees the card in between.
    """
    found: dict[str, float] = page.evaluate(
        """() => new Promise((resolve) => {
            const card = document.querySelector('.first-setup-card');
            new ResizeObserver((_, observer) => {
                observer.disconnect();
                const place = card.getBoundingClientRect();
                const { top, bottom } = getComputedStyle(card, '::before');
                const foot = card.querySelector('.card-foot').getBoundingClientRect();
                resolve({
                    top: place.top,
                    bottom: place.bottom,
                    surface_top: place.top + parseFloat(top),
                    surface_bottom: place.bottom - parseFloat(bottom),
                    foot: foot.bottom,
                    heading: card.querySelector('h2').getBoundingClientRect().top,
                });
            }).observe(card);
        })"""
    )
    return found

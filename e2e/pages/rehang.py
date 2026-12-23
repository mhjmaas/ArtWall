"""Browser test helpers for the art that rearranges on the wall."""

from __future__ import annotations

from playwright.sync_api import Locator, Page

# Every motion of hung artwork waits at its start until a test moves it on.
FREEZE = """(() => {
    const animate = Element.prototype.animate;
    Element.prototype.animate = function (keyframes, options) {
        const motion = animate.call(this, keyframes, options);
        if (motion.id === 'hang') {
            motion.pause();
        }
        return motion;
    };
})()"""
STAND_INS = ".wall-stand-ins > *"
MOTIONS = "document.getAnimations().filter((motion) => motion.id === 'hang')"
# Where the frames of an artwork are now, hung or as copies of what hung before.
FRAMES = """(title) => {
    const id = window.artworkIds[title];
    const boxes = (name) =>
        [...document.querySelectorAll(`[${name}="${CSS.escape(id)}"] .framed-picture`)]
            .map((frame) => frame.getBoundingClientRect())
            .map(({ left, top, width }) => [left, top, width]);
    return { hung: boxes('data-artwork-id'), copies: boxes('data-stands-for') };
}"""


def remember_artworks(page: Page) -> None:
    """Keep the Artwork IDs of what hangs now by title, also for their copies."""
    page.evaluate(
        """() => {
            window.artworkIds = Object.fromEntries(
                [...document.querySelectorAll('#wall [data-artwork-id]')].map(
                    (link) => [link.ariaLabel.split(',')[0], link.dataset.artworkId]));
        }"""
    )


def frames(page: Page, title: str) -> dict[str, list[list[float]]]:
    """Return left, top, and width of the frames that hang, and of the copies."""
    found: dict[str, list[list[float]]] = page.evaluate(FRAMES, title)
    return found


def stand_ins(page: Page) -> Locator:
    """Return the copies of what hung before."""
    return page.locator(STAND_INS)


def type_at_once(page: Page, words: list[str]) -> int:
    """Type words one after another without a pause, and count the copies then."""
    copies: int = page.get_by_role("searchbox").evaluate(
        """(search, [words, standIns]) => {
            const { set } = Object.getOwnPropertyDescriptor(
                HTMLInputElement.prototype, 'value');
            for (const typed of words) {
                set.call(search, typed);
                search.dispatchEvent(new Event('input', { bubbles: true }));
            }
            return document.querySelectorAll(standIns).length;
        }""",
        [words, STAND_INS],
    )
    return copies


def wait_for_motion(page: Page) -> None:
    """Wait until the new wall is on its way from what hung before."""
    page.wait_for_function(f"() => {MOTIONS}.length > 0")


def move_to(page: Page, time: int) -> None:
    """Show the motion as it is after this many milliseconds."""
    page.evaluate(
        f"(time) => {MOTIONS}.forEach((motion) => {{ motion.currentTime = time; }})",
        time,
    )


def finish_motion(page: Page) -> None:
    """Go to the end of the motion."""
    page.evaluate(f"() => {MOTIONS}.forEach((motion) => motion.finish())")

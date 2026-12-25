"""A sender for practice, while no Frame is connected."""

from __future__ import annotations

import logging
from dataclasses import replace

from artwall.artworks.record import ArtworkRecord
from artwall.sending.frames.starting_mat import starts_bare
from artwall.sending.sender import (
    Mat,
    MatColor,
    MatType,
    SenderDescription,
    SendOptions,
    SendResult,
)

logger = logging.getLogger(__name__)

# With the widths that these mats have on a connected Frame, so that a preview does
# not change once there is one.
SAMPLE = SenderDescription(
    practice=True,
    mat_types=(
        MatType("modernthin", "Thin", 5.0),
        MatType("shadowbox", "Shadowbox", 11.0),
        MatType("modernwide", "Wide", 14.0),
    ),
    mat_colors=(
        MatColor("polar", "Polar", "#eeeeea"),
        MatColor("warm", "Warm", "#e3dac7"),
        MatColor("antique", "Antique", "#cfc3a8"),
        MatColor("sage", "Sage", "#8b9683"),
        MatColor("seafoam", "Seafoam", "#9fb5ac"),
        MatColor("navy", "Navy", "#27344a"),
        MatColor("burgundy", "Burgundy", "#5c2430"),
        MatColor("black", "Black", "#1d1d1c"),
    ),
    default_mat_type="shadowbox",
    mats_status="listed",
    start_mat=Mat(type="shadowbox", color="polar"),
)


class MockSender:
    """Logs what it is asked to send, and contacts no TV."""

    async def describe(self, artwork: ArtworkRecord | None = None) -> SenderDescription:
        """Offer a small sample of mats, and the one that a work starts with."""
        bare = artwork is not None and starts_bare(artwork)
        return replace(SAMPLE, start_mat=None) if bare else SAMPLE

    async def send(self, artwork: ArtworkRecord, options: SendOptions) -> SendResult:
        """Log the request and say that it was practice."""
        # Quoted, because a file name may hold a line break.
        logger.info("Practice send of %r with %s", artwork.id, options)
        return SendResult(
            practice=True,
            message="Practice send finished. No TV was contacted, "
            "because no Frame is connected yet.",
        )

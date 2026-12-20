"""A sender for practice, while no Frame is connected."""

from __future__ import annotations

import logging

from artwall.artworks.record import ArtworkRecord
from artwall.sending.sender import (
    MatColor,
    MatType,
    SenderDescription,
    SendOptions,
    SendResult,
)

logger = logging.getLogger(__name__)

SAMPLE = SenderDescription(
    practice=True,
    target=None,
    mat_types=(
        MatType("modernthin", "Thin", 2.6),
        MatType("shadowbox", "Shadowbox", 6),
        MatType("modernwide", "Wide", 10.5),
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
)


class MockSender:
    """Logs what it is asked to send, and contacts no TV."""

    async def describe(self) -> SenderDescription:
        """Offer a small sample of mats."""
        return SAMPLE

    async def send(self, artwork: ArtworkRecord, options: SendOptions) -> SendResult:
        """Log the request and say that it was practice."""
        # Quoted, because a file name may hold a line break.
        logger.info("Practice send of %r with %s", artwork.id, options)
        return SendResult(
            practice=True,
            message="Practice send finished. No TV was contacted, "
            "because no Frame is connected yet.",
        )

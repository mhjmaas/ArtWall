"""HTTP routes for the Frames: connecting, checking, changing, and removing them.

Every route that changes something returns all Frames, as the first one does.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict
from typing import Annotated, Any

from fastapi import APIRouter, Body, HTTPException
from fastapi.concurrency import run_in_threadpool

from artwall.core.form_input import refused_field, validated
from artwall.sending.frames.exceptions import (
    DuplicateFrameNameError,
    FrameNotFoundError,
    UnreadableFramesError,
)
from artwall.sending.frames.household import Household
from artwall.sending.frames.schemas import AddressInput, KeepInput, NameInput
from artwall.sending.sender import SendError


@contextmanager
def frame_problems() -> Iterator[None]:
    """Tell what went wrong with a Frame, in words for the user."""
    try:
        yield
    except FrameNotFoundError as error:
        raise HTTPException(404, "This Frame is not connected any more.") from error
    except DuplicateFrameNameError as error:
        raise refused_field("name", "Another Frame has this name.") from error
    except SendError as error:
        raise HTTPException(
            502,
            {"kind": error.kind, "title": error.title, "advice": error.advice},
        ) from error
    except UnreadableFramesError as error:
        raise HTTPException(500, str(error)) from error
    except OSError as error:
        raise HTTPException(500, "Your Frames could not be stored.") from error


def create_frame_router(household: Household) -> APIRouter:
    """Build the routes of the Frames."""
    router = APIRouter(prefix="/api/frames")
    connecting = household.connecting

    async def everything() -> dict[str, Any]:
        with frame_problems():
            return await run_in_threadpool(household.public)

    @router.get("")
    async def list_frames() -> dict[str, Any]:
        """Tell what is known about the Frames, without asking them."""
        return await everything()

    @router.post("/look")
    async def look(payload: Annotated[Any, Body()]) -> dict[str, Any]:
        """Look whether a Frame is at an address, which shows nothing on the TV."""
        address = validated(AddressInput, payload).address
        with frame_problems():
            return asdict(await connecting.look(address))

    @router.post("")
    async def connect(payload: Annotated[Any, Body()]) -> dict[str, Any]:
        """Have the TV ask whether Artwall may connect. Answers once the user did."""
        address = validated(AddressInput, payload).address
        with frame_problems():
            frame = await connecting.connect(address)
            await household.check(frame.id, by_user=True)
        return {**await everything(), "connected": frame.id}

    @router.post("/stop")
    async def stop(payload: Annotated[Any, Body()]) -> dict[str, Any]:
        """Stop waiting for the user's answer on the TV at an address."""
        connecting.stop(validated(AddressInput, payload).address)
        return await everything()

    @router.post("/{frame_id}/connect")
    async def connect_again(frame_id: str) -> dict[str, Any]:
        """Ask again on a TV that does not accept Artwall any more."""
        with frame_problems():
            await connecting.connect_again(frame_id)
            await household.check(frame_id, by_user=True)
        return await everything()

    @router.post("/{frame_id}/check")
    async def check(frame_id: str, by_user: bool = False) -> dict[str, Any]:
        """Ask a Frame whether it is there and what it shows."""
        with frame_problems():
            await household.check(frame_id, by_user)
        return await everything()

    @router.put("/{frame_id}/address")
    async def move(frame_id: str, payload: Annotated[Any, Body()]) -> dict[str, Any]:
        """Keep another address when the same TV is there. Tells what is there."""
        address = validated(AddressInput, payload).address
        with frame_problems():
            found = await connecting.move(frame_id, address)
            if found.outcome == "same":
                await household.check(frame_id, by_user=True)
        return {**await everything(), "found": asdict(found)}

    @router.put("/{frame_id}/name")
    async def rename(frame_id: str, payload: Annotated[Any, Body()]) -> dict[str, Any]:
        """Give a Frame another name."""
        with frame_problems():
            household.rename(frame_id, validated(NameInput, payload).name)
        return await everything()

    @router.put("/{frame_id}/keep")
    async def keep(frame_id: str, payload: Annotated[Any, Body()]) -> dict[str, Any]:
        """Change how many of the works that Artwall sent stay on a Frame."""
        with frame_problems():
            household.keep(frame_id, validated(KeepInput, payload).keep)
        return await everything()

    @router.put("/{frame_id}/favorite")
    async def make_favorite(frame_id: str) -> dict[str, Any]:
        """Make a Frame the one that sending goes to."""
        with frame_problems():
            household.make_favorite(frame_id)
        return await everything()

    @router.put("/{frame_id}/trial")
    async def show_a_work(frame_id: str) -> dict[str, Any]:
        """Show one of the user's works, to check the connection."""
        with frame_problems():
            await household.trying.show(frame_id)
        return await everything()

    @router.delete("/{frame_id}/trial")
    async def take_off(frame_id: str) -> dict[str, Any]:
        """Show what was there before, and delete that work."""
        with frame_problems():
            await household.trying.take_off(frame_id)
        return await everything()

    @router.delete("/{frame_id}")
    async def remove(frame_id: str, with_works: bool = False) -> dict[str, Any]:
        """Forget a Frame, with or without deleting the works from it."""
        with frame_problems():
            await household.remove(frame_id, with_works)
        return await everything()

    return router

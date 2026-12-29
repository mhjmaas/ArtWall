"""Looking at the art again before every request to the model.

A request repeats all that was said before, so what a user hid since would go to the
model once more: a picture that is an AI image now, or the name of a folder that is no
art folder any more."""

from __future__ import annotations

from fastapi.concurrency import run_in_threadpool
from pydantic_ai.messages import ModelMessage, ModelResponse
from pydantic_ai.models import Model, ModelRequestParameters
from pydantic_ai.models.wrapper import WrapperModel
from pydantic_ai.settings import ModelSettings

from artwall.curator.exceptions import HiddenSinceError, NoArtworkError
from artwall.curator.workbench import Workbench


class OnlyArt(WrapperModel):
    """A model that is asked nothing about what is hidden from the Curator by now."""

    def __init__(self, model: Model, workbench: Workbench) -> None:
        super().__init__(model)
        self._workbench = workbench

    async def request(
        self,
        messages: list[ModelMessage],
        model_settings: ModelSettings | None,
        model_request_parameters: ModelRequestParameters,
    ) -> ModelResponse:
        """Ask the model, or raise NoArtworkError when the work of the task is no art
        any more, and HiddenSinceError when something else that it was told is hidden."""
        await run_in_threadpool(self._look_again)
        return await super().request(messages, model_settings, model_request_parameters)

    def _look_again(self) -> None:
        workbench = self._workbench
        art = workbench.library.catalog.curators_art
        work = workbench.artwork_id
        if work is not None and art.find(work) is None:
            raise NoArtworkError(work)
        if art.hides(workbench.told_works, workbench.told_folders):
            raise HiddenSinceError
        translations = workbench.library.catalog.translations.by_curator
        if translations.hides_entries(workbench.told_entries):
            raise HiddenSinceError
        if workbench.library.catalog.translations.names.hides(workbench.told_proposed):
            raise HiddenSinceError
        for work, words in workbench.told_words.items():
            # Such as notes that name a folder.
            if art.forgot(work, words):
                raise HiddenSinceError
        for without, names in workbench.told_artists.items():
            # An artist can be in the art only by a work that is hidden now.
            if not names <= art.artists(without).names:
                raise HiddenSinceError

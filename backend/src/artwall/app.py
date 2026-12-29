"""Artwall's application: the packages put together, each with its own routes."""

from __future__ import annotations

import logging
from collections.abc import Callable
from contextlib import asynccontextmanager
from functools import partial
from typing import Any

import httpx
from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.staticfiles import StaticFiles

from artwall.adding.alike.making import PrintMaker
from artwall.adding.alike.prints import PrintStore
from artwall.adding.alike.recognizing import Recognizer
from artwall.adding.art_folder import is_art_away
from artwall.adding.router import create_adding_router
from artwall.adding.saving import Saving
from artwall.adding.waiting import PicturesToAdd
from artwall.artworks.record import ArtworkRecord
from artwall.catalog.files.adding import ArtAdder
from artwall.catalog.store import Catalog
from artwall.catalog.texts.language_store import CatalogLanguage
from artwall.catalog.trial_folders import FOLDER, remove_left_copies
from artwall.core.background_task import BackgroundTask
from artwall.core.closing import close_each
from artwall.core.config import Settings
from artwall.core.form_input import tell_wrong_request
from artwall.core.server_log import show_server_log
from artwall.core.settings_file import UnreadableSettingsError
from artwall.curator.curating.work import curate_work
from artwall.curator.curator import Connect, Curator
from artwall.curator.lists.proposing import ListProposing
from artwall.curator.lists.router import create_proposing_router
from artwall.curator.log import CuratorLog
from artwall.curator.model.connection import Limits
from artwall.curator.model.settings import environment_connection
from artwall.curator.model.store import ModelStore, UnreadableModelError
from artwall.curator.model.trial import try_model
from artwall.curator.queue.router import create_queue_router
from artwall.curator.queue.runner import CuratorQueue
from artwall.curator.router import (
    create_curator_log_router,
    create_curator_model_router,
)
from artwall.curator.translating.fetching import Fetching
from artwall.curator.translating.many_names import NamesTranslator
from artwall.curator.translating.router import create_translating_router
from artwall.curator.translating.runner import TranslationOrders
from artwall.curator.translating.work import Translate
from artwall.curator.wikiart_hour import WikiArtHour
from artwall.curator.workbench import Library
from artwall.deleting.router import create_deleting_router
from artwall.deleting.service import ArtworkDeleter, DeletionRecoveryError
from artwall.editing.router import create_edit_router
from artwall.file_names.router import create_file_name_router
from artwall.first_setup.router import create_first_setup_router
from artwall.first_setup.store import SetupStore
from artwall.folder_marks.router import create_folder_mark_router
from artwall.language_choice.choice import LanguageChoice
from artwall.language_choice.router import create_language_router
from artwall.language_choice.store import LanguageStore
from artwall.lists.router import create_list_router
from artwall.lookup.asking.courtesy import Courtesy
from artwall.lookup.results.recent import RecentResults
from artwall.lookup.router import create_lookup_router, create_source_router
from artwall.lookup.sources.source import WikidataSites
from artwall.lookup.sources.store import SourceStore
from artwall.lookup.web.public_addresses import PublicOnly
from artwall.lookup.web.router import create_web_search_router
from artwall.lookup.web.search import WebSearch
from artwall.lookup.wikiart.router import create_wikiart_router
from artwall.saved_searches.router import create_saved_search_router
from artwall.scanning.lifecycle import ScanManager
from artwall.scanning.router import create_scan_router
from artwall.sending.frames.household import Art, FrameOptions, Household
from artwall.sending.frames.router import create_frame_router
from artwall.sending.frames.work_to_try import work_to_try
from artwall.sending.mock import MockSender
from artwall.sending.router import create_sending_router
from artwall.shell.gateway import OnlyThroughGateway
from artwall.shell.page import STATIC_DIR
from artwall.shell.router import create_shell_router
from artwall.starting_over.router import create_starting_over_router
from artwall.starting_over.starting_over import StartingOver
from artwall.startup import prepare_data
from artwall.thumbnails.router import create_thumbnail_router
from artwall.thumbnails.store import ThumbnailStore
from artwall.wall.pages import public_artwork, public_artwork_detail
from artwall.wall.router import create_wall_router

logger = logging.getLogger(__name__)


def create_app(
    settings: Settings | None = None,
    connect: Connect | None = None,
    frame_options: FrameOptions | None = None,
    open_web: Callable[[], httpx.AsyncBaseTransport] = PublicOnly,
) -> FastAPI:
    """Create the standalone Artwall application.

    The Curator connects to its model with connect, when tests give one, and they wait
    less for the Frames with frame_options. With open_web, their websites are on this
    computer.
    """
    show_server_log()
    settings = settings or Settings.from_env()
    catalog = Catalog(settings.data_dir)
    thumbnails = ThumbnailStore(
        settings.art_root, catalog.content_hashes, catalog.vouches_for
    )

    # Worked out before anyone asks for them, because that takes passes over the
    # whole catalog: at startup for the catalog that is there, and for each snapshot.
    filter_options_task = BackgroundTask(
        "artwall-filter-options", lambda: catalog.filter_options()
    )

    def prepare_snapshot() -> None:
        """Ask for what a new snapshot needs, without waiting for it."""
        thumbnails.files.request_cleanup()
        filter_options_task.request()
        queue.notice()
        translating.notice()
        print_maker.request()

    setup = SetupStore(settings.data_dir)
    scan_manager = ScanManager(
        settings,
        catalog,
        on_published=prepare_snapshot,
        # There is hardly anything to keep a wall for yet, and that step tells the user
        # to check the drive.
        may_lose_all=setup.is_at_start,
    )
    deleter = ArtworkDeleter(
        settings.art_root, settings.data_dir, catalog, scan_manager
    )

    def follow_edit() -> None:
        """Tell open windows about an edit, and prepare the next filter options."""
        scan_manager.announce_edit()
        filter_options_task.request()
        queue.notice()
        translating.notice()

    def follow_art() -> None:
        """Follow an edit after which other works hang, or are known."""
        follow_edit()
        print_maker.request()

    def follow_delete() -> None:
        """Follow a deletion with cache, filter, queue, and status cleanup."""
        prepare_snapshot()
        scan_manager.announce_edit()

    language = LanguageChoice(
        LanguageStore(settings.data_dir),
        CatalogLanguage(settings.data_dir),
        follow_edit,
    )
    model_store = ModelStore(
        settings.data_dir, defaults=environment_connection(settings)
    )
    model_limits = Limits(answer_seconds=settings.model_answer_seconds)
    curator_log = CuratorLog(settings.data_dir)
    sources = SourceStore(settings.data_dir)
    courtesy = Courtesy(
        settings.data_dir,
        WikidataSites(
            settings.wikidata_address,
            settings.commons_address,
            settings.wikipedia_address,
        ),
        settings.wikiart_address,
        settings.rijksmuseum_address,
        open_web,
    )
    web = WebSearch(settings.data_dir, courtesy, settings.tavily_address)
    recent = RecentResults()
    curator = Curator(
        Library(lambda: catalog, thumbnails, sources, courtesy, recent, web),
        model_store,
        model_limits,
        curator_log,
        connect=connect,
        # A model that tests give is not at the stored address, so it is not tried.
        try_out=None if connect else partial(try_model, limits=model_limits),
    )
    proposing = ListProposing(curator)
    fetching = Fetching(catalog.translations, sources, courtesy)
    translate = Translate(curator, fetching)
    queue = CuratorQueue(
        catalog,
        partial(curate_work, curator),
        translate_rest=translate.after_curating,
        translate=translate,
        translate_names=NamesTranslator(curator),
        connected=curator.connected,
        answers=curator.answers,
        answer_seconds=model_limits.answer_seconds,
        at_once=curator.at_once,
        on_changed=follow_edit,
        on_state=lambda: translating.notice(),
        wikiart=WikiArtHour(curator.library),
        web_spent_until=web.spent_until,
    )

    def has_model() -> bool:
        try:
            return curator.connected()
        except (OSError, UnreadableModelError):
            return False  # Settings tells what is wrong.

    translating = TranslationOrders(
        catalog,
        fetching,
        connected=has_model,
        curator=queue.telling.translating,
        on_changed=follow_edit,
        on_curators_turn=queue.notice,
    )

    def public_detail(record: ArtworkRecord) -> dict[str, Any]:
        """Serialize a work with what can be translated of it, into the language in
        which it shows."""
        state = catalog.translations.by_curator.state_of(record)
        translation = {
            **state,
            # Only the Curator can, so there is nothing to press without its model.
            "is_offered": state["is_offered"] and has_model(),
        }
        return {**public_artwork_detail(record), "translation": translation}

    def follow_added(work: ArtworkRecord) -> None:
        """Follow a picture that was added, which the first-time setup tells about."""
        try:
            setup.note_added(work.id)
        except (OSError, UnreadableSettingsError):
            # The picture hangs, which matters more than what the setup calls it.
            logger.exception("The setup could not keep that a picture was added")
        follow_art()

    adder = ArtAdder(settings.data_dir, settings.art_root.resolve())
    pictures_to_add = PicturesToAdd(
        settings.data_dir,
        adder.told_by,
        partial(is_art_away, settings.art_root.resolve(), adder),
    )
    saving = Saving(
        settings.art_root,
        catalog,
        pictures_to_add,
        scan_manager,
        recent,
        follow_added,
    )
    prints = PrintStore(settings.data_dir)
    print_maker = PrintMaker(
        settings.data_dir, prints, catalog, thumbnails, saving.is_read_only
    )
    recognizer = Recognizer(prints, catalog, thumbnails, pictures_to_add)

    household = Household(
        settings.data_dir,
        Art(
            find=catalog.find,
            choose=partial(work_to_try, catalog),
            original=thumbnails.source_path,
            public=public_artwork,
        ),
        frame_options or FrameOptions(),
    )

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        # First, because everything else writes to the data directory.
        prepare_data(settings.data_dir)
        try:
            deleter.recover()
        except (DeletionRecoveryError, ValueError, OSError):
            # Keep the journal for the next start, when the drive or disk works again.
            logger.exception("Artwall could not recover an interrupted deletion")
        remove_left_copies(settings.data_dir / FOLDER)
        # Before a scan finds what a crash left.
        saving.start()
        thumbnails.files.start()
        filter_options_task.start()
        scan_manager.start()
        pictures_to_add.start()
        print_maker.start()
        await queue.start()
        await translating.start()
        try:
            yield
        finally:
            await close_each(
                household.close,
                proposing.close,
                translating.close,
                queue.close,
                recognizer.close,
                print_maker.close,
                pictures_to_add.close,
                scan_manager.close,
                filter_options_task.close,
                thumbnails.files.close,
            )

    app = FastAPI(title="Artwall", lifespan=lifespan)
    app.add_exception_handler(RequestValidationError, tell_wrong_request)
    app.state.settings = settings
    app.state.catalog = catalog
    app.state.scan_manager = scan_manager
    # The wall's routes take any path under /api/art/ for an artwork's details, so
    # the thumbnail's and the original's come first.
    app.include_router(create_thumbnail_router(catalog, thumbnails))
    app.include_router(create_scan_router(scan_manager, follow_art))
    app.include_router(create_deleting_router(deleter, follow_delete))
    app.include_router(create_wall_router(catalog, public_detail))
    app.include_router(create_edit_router(catalog, public_detail, follow_edit, recent))
    app.include_router(
        create_adding_router(pictures_to_add, saving, recognizer, public_detail)
    )
    app.include_router(create_saved_search_router(catalog.saved_searches))
    app.include_router(
        create_folder_mark_router(catalog.folder_marks, settings.art_root, follow_edit)
    )
    app.include_router(create_file_name_router(catalog.file_names, follow_edit))
    app.include_router(create_list_router(catalog.lists, follow_edit))
    app.include_router(create_language_router(language))
    app.include_router(create_wikiart_router(sources, courtesy))
    app.include_router(create_source_router(sources, courtesy))
    app.include_router(create_web_search_router(web))
    app.include_router(create_lookup_router(sources, recent, courtesy, catalog))
    app.state.curator = curator
    app.state.proposing = proposing
    app.include_router(
        create_curator_model_router(
            model_store,
            model_limits,
            Limits(answer_seconds=settings.model_lookup_seconds),
            language.get,
        )
    )
    app.include_router(create_curator_log_router(curator_log))
    app.include_router(create_proposing_router(proposing))
    app.include_router(create_queue_router(queue))
    app.include_router(create_translating_router(translating))
    app.include_router(
        create_first_setup_router(setup, queue, catalog, language.is_chosen)
    )
    app.include_router(create_frame_router(household))
    app.include_router(
        create_sending_router(catalog, MockSender(), household.sending.to)
    )
    app.include_router(
        create_starting_over_router(
            StartingOver(
                catalog,
                scan_manager,
                queue,
                translating,
                proposing,
                curator_log,
                setup,
                household,
                pictures_to_add.drop_all,
                (
                    model_store.remove,
                    sources.remove_all,
                    web.settings.remove,
                    partial(courtesy.contact.set, None),
                    language.forget,
                ),
            )
        )
    )
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
    app.include_router(create_shell_router(language.get))
    if settings.gateway is not None:
        app.add_middleware(
            OnlyThroughGateway,
            gateway=settings.gateway,
            direct_port=settings.direct_port,
        )
    return app


app = create_app()

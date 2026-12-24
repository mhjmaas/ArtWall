"""Every tool by its name."""

from __future__ import annotations

from pydantic_ai import Tool

from artwall.curator.task import ToolName
from artwall.curator.tools.answers import reported
from artwall.curator.tools.art import (
    find_art,
    look_through_art_folders,
    read_artwork,
)
from artwall.curator.tools.artist_works import list_artist_works
from artwall.curator.tools.describing import find_description
from artwall.curator.tools.lists import read_lists
from artwall.curator.tools.looking import look_at_picture
from artwall.curator.tools.sources import search_sources
from artwall.curator.tools.web.reading import read_web_page
from artwall.curator.tools.web.search import search_web
from artwall.curator.tools.where import ANYWHERE, WITH_ARTISTS, offering
from artwall.curator.workbench import Workbench

TOOLS: dict[ToolName, Tool[Workbench]] = {
    "look_through_art_folders": Tool(reported(look_through_art_folders)),
    "find_art": Tool(reported(find_art)),
    "read_artwork": Tool(reported(read_artwork)),
    "look_at_picture": Tool(reported(look_at_picture)),
    "read_lists": Tool(reported(read_lists)),
    "search_sources": Tool(reported(search_sources), prepare=offering(ANYWHERE)),
    "list_artist_works": Tool(
        reported(list_artist_works), prepare=offering(WITH_ARTISTS)
    ),
    "find_description": Tool(reported(find_description)),
    "search_web": Tool(reported(search_web)),
    "read_web_page": Tool(reported(read_web_page)),
}

# The tools that send pictures, which only a model that is to see them gets.
PICTURE_TOOLS: frozenset[ToolName] = frozenset({"look_at_picture"})

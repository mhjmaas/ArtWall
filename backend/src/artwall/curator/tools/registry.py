"""Every tool by its name."""

from __future__ import annotations

from pydantic_ai import Tool

from artwall.curator.task import ToolName
from artwall.curator.tools.answers import reported
from artwall.curator.tools.art import (
    find_art,
    look_at_picture,
    look_through_art_folders,
    read_artwork,
)
from artwall.curator.tools.artist_works import (
    list_artist_works,
    list_artist_works_in_wikiart,
)
from artwall.curator.tools.lists import read_lists
from artwall.curator.tools.sources import (
    look_at_found_picture,
    search_sources,
    search_wikiart,
)
from artwall.curator.tools.web.reading import read_web_page
from artwall.curator.tools.web.search import search_web
from artwall.curator.tools.wikiart import read_wikiart
from artwall.curator.tools.wikipedia import read_wikipedia, search_wikipedia
from artwall.curator.workbench import Workbench

TOOLS: dict[ToolName, Tool[Workbench]] = {
    "look_through_art_folders": Tool(reported(look_through_art_folders)),
    "find_art": Tool(reported(find_art)),
    "read_artwork": Tool(reported(read_artwork)),
    "look_at_picture": Tool(reported(look_at_picture)),
    "read_lists": Tool(reported(read_lists)),
    "search_sources": Tool(reported(search_sources)),
    "search_wikiart": Tool(reported(search_wikiart)),
    "read_wikiart": Tool(reported(read_wikiart)),
    "list_artist_works": Tool(reported(list_artist_works)),
    "list_artist_works_in_wikiart": Tool(reported(list_artist_works_in_wikiart)),
    "look_at_found_picture": Tool(reported(look_at_found_picture)),
    "read_wikipedia": Tool(reported(read_wikipedia)),
    "search_wikipedia": Tool(reported(search_wikipedia)),
    "search_web": Tool(reported(search_web)),
    "read_web_page": Tool(reported(read_web_page)),
}

# The tools that send pictures, which only a model that is to see them gets.
PICTURE_TOOLS: frozenset[ToolName] = frozenset(
    {"look_at_picture", "look_at_found_picture"}
)

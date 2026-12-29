"""How each language makes the headings of the wall from the filters. Not in a browser,
because there are too many combinations of them to look at one by one."""

from __future__ import annotations

from typing import Any

from support.frontend_modules import run_in_frontend

HEADINGS = """
const { sharedMessages } = await load("/src/lib/language/messages.ts");
const { wallSections } = await load("/src/lib/wallSections.ts");
const { initialFilters } = await load("/src/lib/wallState.ts");
const hangs = [{ key: "", name: "", count: 1240 }, { key: "Art/Sea", name: "Art/Sea", count: 1 }];
return Object.entries(sharedMessages).map(([, words]) =>
  %s.map((chosen) => {
    const filters = { ...initialFilters, ...chosen };
    const wall = { filters, group: "folder", called: {} };
    const [atRoot, inFolder] = wallSections(hangs, wall, words);
    return [
      atRoot.heading?.title, atRoot.heading?.detail,
      atRoot.name, atRoot.heading?.note, inFolder.heading.detail, inFolder.heading.note,
    ];
  }),
);
"""


def headings(*chosen: str) -> list[list[Any]]:
    """Return the English and the Dutch heading for each choice of filters."""
    return run_in_frontend(HEADINGS % f"[{', '.join(chosen)}]")


def assert_headings(expected: dict[str, tuple[str, str, str, str]]) -> None:
    """Compare the title of each filter alone, and the words for it under another, in
    both languages."""
    english, dutch = headings(*expected)
    found = {
        chosen: (en[0], en[4].removeprefix("Art, "), nl[0], nl[4].removeprefix("Art, "))
        for chosen, en, nl in zip(expected, english, dutch, strict=True)
    }
    assert found == expected


def test_one_two_and_many_names_of_a_user() -> None:
    saved = "{ source: 'sidecar', name: '%s' }"
    many = ", ".join(saved % name for name in ("Sea", "Sky", "Snow", "Sun", "Ice"))
    assert_headings(
        {
            "{ selectedArtists: ['Klimt'] }": (
                "Klimt",
                "by Klimt",
                "Klimt",
                "van Klimt",
            ),
            "{ selectedArtists: ['Klimt', 'Monet'] }": (
                "Klimt or Monet",
                "by Klimt or Monet",
                "Klimt of Monet",
                "van Klimt of Monet",
            ),
            # Four still fit under a title, but not in one.
            "{ selectedArtists: ['Klimt', 'Monet', 'Degas', 'Manet'] }": (
                "Klimt, Monet or 2 others",
                "by Klimt, Monet, Degas or Manet",
                "Klimt, Monet of 2 anderen",
                "van Klimt, Monet, Degas of Manet",
            ),
            "{ selectedArtists: ['Klimt', 'Monet', 'Degas', 'Manet', 'Goya'] }": (
                "Klimt, Monet or 3 others",
                "by Klimt, Monet, Degas or 2 others",
                "Klimt, Monet of 3 anderen",
                "van Klimt, Monet, Degas of 2 anderen",
            ),
            "{ selectedStyles: ['Cubism', 'Pop Art'] }": (
                "Cubism or Pop Art",
                "Cubism or Pop Art",
                "Cubism of Pop Art",
                "Cubism of Pop Art",
            ),
            "{ selectedTags: ['boats'] }": (
                "boats",
                "tagged boats",
                "boats",
                "met tag boats",
            ),
            "{ selectedTags: ['boats', 'sea', 'sky', 'snow'] }": (
                "boats, sea or 2 others",
                "tagged boats, sea or 2 others",
                "boats, sea of 2 andere",
                "met tag boats, sea of 2 andere",
            ),
            f"{{ selectedCollections: [{many}] }}": (
                "Sea, Sky or 3 others",
                "in Sea, Sky or 3 others",
                "Sea, Sky of 3 andere",
                "in Sea, Sky of 3 andere",
            ),
        }
    )


def test_works_without_an_artist_or_a_style() -> None:
    assert_headings(
        {
            "{ selectedArtists: ['~none'] }": (
                "Artist unknown",
                "by an unknown artist",
                "Kunstenaar onbekend",
                "van een onbekende kunstenaar",
            ),
            "{ selectedArtists: ['Klimt', '~none'] }": (
                "Klimt or Artist unknown",
                "by Klimt or an unknown artist",
                "Klimt of kunstenaar onbekend",
                "van Klimt of een onbekende kunstenaar",
            ),
            "{ selectedStyles: ['Cubism', '~none'] }": (
                "Cubism or No style yet",
                "Cubism or no style yet",
                "Cubism of nog geen stijl",
                "Cubism of nog zonder stijl",
            ),
        }
    )


def test_every_period_has_its_own_preposition_in_dutch() -> None:
    assert_headings(
        {
            "{ selectedYears: ['before-1600'] }": (
                "Before 1600",
                "from before 1600",
                "Vóór 1600",
                "van vóór 1600",
            ),
            "{ selectedYears: ['1880-1889', '1600-1699', 'before-1600'] }": (
                "Before 1600, 1600s or 1880s",
                "from before 1600, the 1600s or the 1880s",
                "Vóór 1600, 1600–1699 of jaren 1880",
                "van vóór 1600, uit 1600–1699 of uit de jaren 1880",
            ),
            "{ selectedYears: ['1800-1849', 'from-1950', 'no-year'] }": (
                "1800 to 1849, 1950 and later or Year unknown",
                "from 1800 to 1849, 1950 or later or an unknown year",
                "1800–1849, 1950 en later of jaar onbekend",
                "uit 1800–1849, uit 1950 of later of zonder jaar",
            ),
            "{ selectedYears: ['before-1600', '1600-1699', '1700-1799', '1880-1889'] }": (
                "Before 1600, 1600s or 2 others",
                "from before 1600, the 1600s or 2 others",
                "Vóór 1600, 1600–1699 of 2 andere",
                "van vóór 1600, uit 1600–1699 of uit 2 andere periodes",
            ),
        }
    )


def test_kinds_statuses_favorites_and_a_search() -> None:
    assert_headings(
        {
            "{ selectedKinds: ['art'] }": ("Art", "only art", "Kunst", "alleen kunst"),
            "{ selectedKinds: ['art', 'ai-image', 'other'] }": (
                "Art, AI images or Other",
                "only art, AI images or other pictures",
                "Kunst, AI-afbeeldingen of overig",
                "alleen kunst, AI-afbeeldingen of overige afbeeldingen",
            ),
            "{ selectedStatuses: ['waiting'] }": (
                "Waiting",
                "waiting",
                "Wachten",
                "in de wachtrij",
            ),
            "{ selectedStatuses: ['curated', 'unable-to-match'] }": (
                "Curated or Unable to match",
                "curated or unable to match",
                "Gecureerd of geen match gevonden",
                "gecureerd of zonder match",
            ),
            (
                "{ selectedStatuses: ['match-not-confirmed', 'checked-by-you',"
                " 'waiting', 'not-curated'] }"
            ): (
                "Match not confirmed, Checked by you or 2 others",
                "match not confirmed, checked by you or 2 others",
                "Match niet bevestigd, door jou nagekeken of 2 andere",
                (
                    "met een match die niet bevestigd is, door jou nagekeken"
                    " of met 2 andere statussen"
                ),
            ),
            "{ favoritesOnly: true }": (
                "Favorites",
                "favorites only",
                "Favorieten",
                "alleen favorieten",
            ),
            "{ untranslated: 'nl' }": (
                "Not translated to Dutch",
                "not translated to Dutch",
                "Niet vertaald naar het Nederlands",
                "niet vertaald naar het Nederlands",
            ),
            "{ query: ' night ' }": (
                "“night”",
                "matching “night”",
                "“night”",
                "met “night”",
            ),
        }
    )


def test_the_folders_that_filter_have_their_paths_below() -> None:
    english, dutch = headings(
        "{ selectedFolders: ['Art/Sea', 'Art/Sky'], query: 'x' }",
        "{ selectedFolders: ['Art/Sea', 'Ice', 'Snow', 'Sun'] }",
    )
    assert [one[:2] for one in english] == [
        ["Sea or Sky", "Art, matching “x”"],
        ["Sea, Ice or 2 others", "Art / Sea, Ice or 2 others"],
    ]
    assert [one[:2] for one in dutch] == [
        ["Sea of Sky", "Art, met “x”"],
        ["Sea, Ice of 2 andere", "Art / Sea, Ice of 2 andere"],
    ]


def test_all_kinds_of_filters_together() -> None:
    everything = """{
        selectedStatuses: ["curated"],
        selectedCollections: [{ source: "sidecar", name: "Hall" }],
        selectedStyles: ["Cubism"], selectedTags: ["boats"], selectedKinds: ["art"],
        selectedArtists: ["Klimt", "Monet"], selectedYears: ["1880-1889"],
        favoritesOnly: true, query: "sea",
    }"""
    english, dutch = headings(everything, "{}")
    assert english[0] == [
        "Curated",
        (
            "in Hall, Cubism, tagged boats, only art, by Klimt or Monet,"
            " from the 1880s, favorites only, matching “sea”"
        ),
        "Curated",
        "1,240 works",
        (
            "Art, curated, in Hall, Cubism, tagged boats, only art, by Klimt or Monet,"
            " from the 1880s, favorites only, matching “sea”"
        ),
        "1 work",
    ]
    assert dutch[0] == [
        "Gecureerd",
        (
            "in Hall, Cubism, met tag boats, alleen kunst, van Klimt of Monet,"
            " uit de jaren 1880, alleen favorieten, met “sea”"
        ),
        "Gecureerd",
        "1.240 werken",
        (
            "Art, gecureerd, in Hall, Cubism, met tag boats, alleen kunst,"
            " van Klimt of Monet, uit de jaren 1880, alleen favorieten, met “sea”"
        ),
        "1 werk",
    ]
    # Without filters, the art root has no heading, and only the map names it.
    assert [english[1][2], dutch[1][2]] == ["Art root", "Kunstmap"]


def test_works_without_what_the_wall_is_grouped_by() -> None:
    found = run_in_frontend(
        """
        const { sharedMessages } = await load("/src/lib/language/messages.ts");
        const { wallSections } = await load("/src/lib/wallSections.ts");
        const { initialFilters: filters } = await load("/src/lib/wallState.ts");
        const without = {
          artist: "", style: "", year: "no-year", tag: "", collection: "",
        };
        return Object.values(sharedMessages).map((words) =>
          Object.entries(without).map(([group, key]) => wallSections(
            [{ key, name: null, count: 1 }], { filters, group, called: {} }, words,
          )[0].name),
        );
        """
    )
    assert found == [
        [
            "Artist unknown",
            "No style yet",
            "Year unknown",
            "No tags yet",
            "In no collection",
        ],
        [
            "Kunstenaar onbekend",
            "Nog geen stijl",
            "Jaar onbekend",
            "Nog geen tags",
            "In geen collectie",
        ],
    ]

"""That the page says in English what an earlier Artwall stored as a sentence. The upgrade
of the catalog and the words of the page are written apart from each other."""

from __future__ import annotations

import json

from artwall.catalog.step_codes import STEPS
from artwall.catalog.step_reasons import REASONS
from artwall.core.codes import known_codes, told
from support.frontend_modules import run_in_frontend


def test_a_code_reads_as_the_sentence_that_it_came_from() -> None:
    codes = [
        {"code": code, "values": known_codes()[code]} for code in sorted(STEPS.codes)
    ]
    codes += [
        dict(told("page-not-read", why={"code": code, "values": known_codes()[code]}))
        for code in sorted(REASONS.codes)
    ]
    # What the examples leave out: nothing, one, and more than two.
    codes += [
        dict(one)
        for one in (
            told("works-found", works=0),
            told("works-found", works=1),
            told("details-read", title=""),
            told("result-looked-at", title="", source="Wikidata"),
            told("pictures-compared-in-part", others=1, left=30),
            told("work-recognized-on-web", sites=["a.example", "b.example"]),
            told("work-recognized-on-web", sites=["a.com", "b.com", "c.com"]),
            told(
                "facts-taken",
                taken=[
                    {"facts": ["title", "artist"], "site": "a.com"},
                    {"facts": ["year"], "site": "b.com"},
                ],
            ),
            told(
                "facts-taken",
                taken=[{"facts": ["title", "artist", "year"], "site": "a.com"}],
            ),
            told("page-not-read", why=told("source-busy", source="A", seconds=120)),
            told("page-not-read", why=told("source-busy", source="A", seconds=1)),
            told("page-not-read", why=told("work-searches-spent", searches=1)),
            told("page-not-read", why=told("web-service-busy", service="searxng")),
        )
    ]

    said = run_in_frontend(
        f"""
        const {{ codeWords }} = await load("/src/lib/language/codes/list.ts");
        const {{ codes }} = await load("/src/lib/language/codes/en.ts");
        return {json.dumps(codes)}.map((told) => codeWords(told, codes));
        """
    )

    assert {words: STEPS.told(words) for words in said} == dict(
        zip(said, codes, strict=True)
    )

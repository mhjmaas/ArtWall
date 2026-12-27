"""How each language says the periods, and the works without an artist or a style, in a
sentence. Not in a browser, because the headings around them have not all moved yet."""

from __future__ import annotations

from support.frontend_modules import run_in_frontend


def test_a_period_has_another_form_inside_a_sentence() -> None:
    found = run_in_frontend(
        """
        const { sharedMessages } = await load("/src/lib/language/messages.ts");
        const { periodOf } = await load("/src/lib/periods.ts");
        const codes = [
          "before-1600", "1600-1699", "1800-1849", "1880-1889", "from-1950", "no-year",
        ];
        const join = (names) => names.join(" | ");
        return Object.fromEntries(Object.entries(sharedMessages).map(
          ([language, { labels }]) => [language, [
            labels.inSentence.periods(codes.map(periodOf), join),
            labels.inSentence.artists([null, "Klimt"], join),
            labels.inSentence.styles([null, "Cubism"], join),
          ]],
        ));
        """
    )

    years, *others = found["en"]
    assert years == (
        "from before 1600 | the 1600s | 1800 to 1849 | the 1880s | 1950 or later"
        " | an unknown year"
    )
    assert others == [
        "by an unknown artist | Klimt",
        "no style yet | Cubism",
    ]
    years, *others = found["nl"]
    assert years == (
        "van vóór 1600 | uit 1600–1699 | uit 1800–1849 | uit de jaren 1880"
        " | uit 1950 of later | zonder jaar"
    )
    assert others == [
        "van een onbekende kunstenaar | Klimt",
        "nog zonder stijl | Cubism",
    ]

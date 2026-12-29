"""What the page makes of the codes that the server tells. Not in a browser, because no
form shows them yet."""

from __future__ import annotations

from support.frontend_modules import run_in_frontend


def test_a_form_says_what_was_told_of_each_field() -> None:
    """After an update, a page that is still open meets codes that it does not know. It
    says so, instead of nothing. What is for programmers it leaves out."""
    found = run_in_frontend(
        """
        const { RequestError, fieldProblems, reasonOf } =
          await load("/src/lib/requestErrors.ts");
        const { sharedMessages: { en, nl } } =
          await load("/src/lib/language/messages.ts");
        const error = new RequestError(422, [
          {
            loc: ["body", "year"], msg: "Input should be a valid integer",
            code: "not-accepted", values: {},
          },
          { loc: ["body", "folder"], code: "folder-not-there", values: { folder: "x" } },
          { loc: ["body", "title"], code: "from-the-future", values: {} },
          { loc: ["body", "artist"], msg: "Only for programmers" },
        ]);
        const whole = (detail) => reasonOf(new RequestError(404, detail), nl);
        return {
          en: fieldProblems(error, en),
          nl: fieldProblems(error, nl),
          newer: whole({ code: "from-the-future", values: {} }),
          words: whole("Not Found"),
        };
        """
    )

    newer = (
        "Artwall is bijgewerkt. Laad deze pagina opnieuw om te lezen wat hier staat."
    )
    assert found["nl"] == {
        "year": "Dit kan Artwall niet gebruiken.",
        "folder": "Deze map zit niet in je kunstmap.",
        "title": newer,
    }
    assert found["en"] == {
        "year": "This is not something that Artwall can use.",
        "folder": "This folder is not in your art folder.",
        "title": "Artwall was updated. Load this page again to read what it says here.",
    }
    assert found["newer"] == newer
    assert found["words"] == "Het verzoek is mislukt (404)."


def test_only_a_code_with_its_values_has_words() -> None:
    """An older or newer server can tell what this page does not know."""
    known = run_in_frontend(
        """
        const { isToldCode } = await load("/src/lib/language/codes/list.ts");
        return [
          { code: "folder-not-there", values: { folder: "x" } },
          { code: "folder-not-there", values: { folder: "x", more: 1 } },
          { code: "folder-not-there", values: { folder: ["x"] } },
          { code: "folder-not-there", values: {} },
          { code: "folder-not-there" },
          { code: "from-the-future", values: {} },
          { code: "toString", values: {} },
        ].map(isToldCode);
        """
    )

    assert known == [True, True, False, False, False, False, False]


def test_every_code_has_words_of_its_own_in_each_language_with_its_values() -> None:
    """With the values of codes.json: the last name of a folder, and small numbers as
    they are. Seconds can be told as minutes, and a value with values has
    words of its own, as the parts of a work have. A language is told by its name in
    the language of the page."""
    said = run_in_frontend(
        """
        const { default: list } = await load("/../backend/src/artwall/core/codes.json");
        const { codeWords, wordsWithTitle } =
          await load("/src/lib/language/codes/list.ts");
        const said = (told, { codes }) =>
          codeWords(told, codes) + (wordsWithTitle(told, codes)?.note ?? "");
        const { sharedMessages: { en, nl } } =
          await load("/src/lib/language/messages.ts");
        const { english, dutch } = await load("/src/lib/language/writing.ts");
        const asWritten = (values, { languageName }) =>
          Object.entries(values)
            .filter(([name]) => !["seconds", "parts"].includes(name))
            .map(([name, one]) => name === "language" ? languageName(one) : one)
            .map((one) => String(one).split("/").at(-1))
            .filter((one) => !one.startsWith("[object"));
        const groups = Object.keys(list).filter((name) => name.startsWith("curator"));
        return ["adding", "language", "sending", ...groups].flatMap((group) =>
          Object.entries(list[group]).map(([code, values]) => ({
            code,
            en: said({ code, values }, en),
            nl: said({ code, values }, nl),
            values: {
              en: asWritten(values, english),
              nl: asWritten(values, dutch),
            },
          })),
        );
        """
    )

    assert len(said) > 40
    for one in said:
        assert one["en"] != one["nl"], one["code"]
        for language, values in one["values"].items():
            for value in values:
                assert value in one[language], one["code"]


def test_a_code_in_a_value_is_told_in_the_language_of_the_rest() -> None:
    said = run_in_frontend(
        """
        const { codeWords, isToldCode } = await load("/src/lib/language/codes/list.ts");
        const { sharedMessages: { en, nl } } =
          await load("/src/lib/language/messages.ts");
        const failed = (why) =>
          ({ code: "source-not-searched", values: { source: "Rijksmuseum", why } });
        const told = failed({ code: "source-slow", values: { source: "Rijksmuseum" } });
        return {
          known: [told, failed("It was slow."), failed({ code: "unknown", values: {} })]
            .map(isToldCode),
          en: codeWords(told, en.codes),
          nl: codeWords(told, nl.codes),
        };
        """
    )

    assert said == {
        "known": [True, False, False],
        "en": "Could not search Rijksmuseum: Rijksmuseum took too long to answer.",
        "nl": "Kon niet zoeken in het Rijksmuseum:"
        " Het Rijksmuseum deed te lang over een antwoord.",
    }


def test_the_sources_that_did_not_answer_are_told_for_any_number_of_them() -> None:
    said = run_in_frontend(
        """
        const { codeWords } = await load("/src/lib/language/codes/list.ts");
        const { sharedMessages: { en, nl } } =
          await load("/src/lib/language/messages.ts");
        const silent = [
          ["sources-silent", ["Rijksmuseum"]],
          ["sources-silent", ["Wikidata", "Rijksmuseum"]],
          ["many-sources-silent", ["Wikidata", "WikiArt", "Rijksmuseum"]],
        ].map(([code, sources]) => ({ code, values: { sources } }));
        const all = (codes) => silent.map((told) => codeWords(told, codes));
        return { en: all(en.codes), nl: all(nl.codes) };
        """
    )

    again = "did not answer, so this work is worth curating again."
    helps = "geen antwoord. Het kan helpen om dit werk opnieuw te cureren."
    assert said == {
        "en": [
            f"Rijksmuseum {again}",
            f"Wikidata and Rijksmuseum {again}",
            f"Wikidata, WikiArt, Rijksmuseum and others {again}",
        ],
        "nl": [
            f"Het Rijksmuseum gaf {helps}",
            f"Wikidata en het Rijksmuseum gaven {helps}",
            f"Wikidata, WikiArt, het Rijksmuseum en andere bronnen gaven {helps}",
        ],
    }


def test_a_reason_of_the_curator_keeps_its_words_and_ends_once() -> None:
    said = run_in_frontend(
        """
        const { codeWords } = await load("/src/lib/language/codes/list.ts");
        const { sharedMessages: { nl } } =
          await load("/src/lib/language/messages.ts");
        return ["It is a letter", "It is a letter.", "Is it art?"].map((why) =>
          codeWords({ code: "no-style-fits", values: { why } }, nl.codes),
        );
        """
    )

    assert said == [
        "Geen stijl: It is a letter.",
        "Geen stijl: It is a letter.",
        "Geen stijl: Is it art?",
    ]

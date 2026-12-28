"""What the page makes of the codes that the server tells. Not in a browser, because no
form shows them yet."""

from __future__ import annotations

from support.frontend_modules import run_in_frontend


def test_a_form_shows_the_words_of_a_code_before_those_for_programmers() -> None:
    """A form whose words have not moved yet gives no messages, and shows the old
    ones."""
    found = run_in_frontend(
        """
        const { RequestError, fieldProblems } = await load("/src/lib/requestErrors.ts");
        const { sharedMessages } = await load("/src/lib/language/messages.ts");
        const error = new RequestError(422, [
          {
            loc: ["body", "year"], msg: "Input should be a valid integer",
            code: "not-accepted", values: {},
          },
          { loc: ["body", "title"], msg: "Enter a title." },
          { loc: ["body", "folder"], code: "folder-not-there", values: { folder: "x" } },
        ]);
        return {
          moved: fieldProblems(error, sharedMessages.nl),
          old: fieldProblems(error),
        };
        """
    )

    assert found["moved"] == {
        "year": "Dit kan Artwall niet gebruiken.",
        "title": "Enter a title.",
        "folder": "Deze map zit niet in je kunstmap.",
    }
    assert found["old"] == {
        "year": "Input should be a valid integer",
        "title": "Enter a title.",
        "folder": "This folder is not in your art folder.",
    }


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
    they are. Seconds can be told as minutes, and a code that is a value has words of
    its own."""
    said = run_in_frontend(
        """
        const { default: list } = await load("/../backend/src/artwall/core/codes.json");
        const { codeWords, wordsWithTitle } =
          await load("/src/lib/language/codes/list.ts");
        const said = (told, { codes }) =>
          codeWords(told, codes) + (wordsWithTitle(told, codes)?.note ?? "");
        const { sharedMessages: { en, nl } } =
          await load("/src/lib/language/messages.ts");
        const asWritten = (values) =>
          Object.entries(values)
            .filter(([name, one]) => name !== "seconds" && one.code === undefined)
            .map(([, one]) => String(one).split("/").at(-1));
        const groups = Object.keys(list).filter((name) => name.startsWith("curator"));
        return ["adding", "sending", ...groups].flatMap((group) =>
          Object.entries(list[group]).map(([code, values]) => ({
            code,
            values: asWritten(values),
            en: said({ code, values }, en),
            nl: said({ code, values }, nl),
          })),
        );
        """
    )

    assert len(said) > 40
    for one in said:
        assert one["en"] != one["nl"], one["code"]
        for value in one["values"]:
            assert value in one["en"], one["code"]
            assert value in one["nl"], one["code"]

"""When something is to blame itself for a model that does not answer."""

from __future__ import annotations

from artwall.curator.queue.breaking import Breaking


def test_a_model_that_answers_nothing_blames_nothing() -> None:
    breaking = Breaking()

    for _ in range(3):
        for one in ("a", "b"):
            assert not breaking.no_answer(one, refused=True)


def test_what_fails_again_after_others_were_answered_is_to_blame() -> None:
    breaking = Breaking()
    breaking.answered("a")
    assert not breaking.no_answer("b", refused=False)
    # The model can be gone since.
    assert not breaking.no_answer("b", refused=False)

    breaking.answered("c")

    assert breaking.no_answer("b", refused=False)
    breaking.answered("b")
    assert not breaking.no_answer("b", refused=False)


def test_the_last_one_is_to_blame_when_it_is_refused_again() -> None:
    """No other one is left to tell that the model answers."""
    breaking = Breaking()
    breaking.answered("a")

    assert not breaking.no_answer("b", refused=True)
    assert breaking.no_answer("b", refused=True)

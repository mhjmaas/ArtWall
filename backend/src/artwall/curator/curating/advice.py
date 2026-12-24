"""What the Curator is told to do next while it curates a work: its advice for the
situations that tools name, and what several of its rules tell it alike."""

from __future__ import annotations

from artwall.curator.situations import Advice

LOOK_AT_BOTH = (
    "Look at both pictures first, with look_at_picture: the user's, and that of the"
    " result."
)
NOT_RECOGNIZED = (
    "You do not see pictures, and Artwall did not recognize the user's work in this"
    " one."
)
GIVE_UP = "Otherwise say “no clear match”, with this result among those you considered."
USE_TEXT = (
    "When the result is the same work, rewrite the description from a text, with the"
    " reference of that text as description_from. The result itself stays the match."
)
ADVICE: Advice = {
    "recognized": (
        "The result with same_picture shows the user's work. If you can see pictures,"
        " look at its picture and at the user's first, unless you did already. When it"
        " is by the same artist, it is the same work, also when its title differs: save"
        " it now. Go on looking only when the artist is another, or when you see that"
        " it is another work after all."
    ),
    "recognized and shown": (
        "The result with same_picture shows the user's work and is by the same artist,"
        " so it is the same work, also when its title differs. Its picture and the"
        " user's are with this request, so do not look at them again. Go on looking"
        " only when you see that it is another work after all."
    ),
    "recognized, not shown": (
        "The result with same_picture shows the user's work and is by the same artist,"
        " so it is the same work, also when its title differs. If you can see pictures,"
        " first look at its picture and at the user's, unless they came with this"
        " request. Go on looking only when you see that it is another work after all."
    ),
    "recognized in several": (
        "Artwall recognized the user's work in several results by the same artist, the"
        " likeliest first. They can be versions or copies, so choose the one whose"
        " picture and title fit best. If you can see pictures, look only at those that"
        " did not come with this request. What is said here about a description is"
        " about the first: when you choose another and the description may change, use"
        " find_description with its reference."
    ),
    "then save": (
        "Then save the details right away, with the result that is the same work."
    ),
    "sources left": (
        "When one of the results is clearly the same work, save it now. Only when none"
        " is, use search_sources for those in not_searched too, in that order."
    ),
    "works left": (
        "There was no time to compare the rest. When one of these is clearly the same"
        " work, save it now. Only when none is, use list_artist_works with the same"
        " artist to go on."
    ),
    "works and sources left": (
        "When one of the results is clearly the same work, save it now. Only when none"
        " is, go on: use list_artist_works with the same artist for the works that"
        " there was no time to compare, and then search_sources for those in"
        " not_searched, in that order."
    ),
    "no time left": (
        "This task has no time to compare the rest. Decide with those that were"
        " compared, and say in the notes how many are left."
    ),
    "described": USE_TEXT,
    "perhaps described": (
        f"{USE_TEXT} Before you use one with may_be_another_work, look at its picture"
        " and at the user's: use it only when it is the same work."
    ),
    "not described": "Nothing describes this work, so leave the description out.",
    "not described yet": (
        "Nothing that describes this work was found yet, but not every place could be"
        " asked. Use find_description with the reference of the result once more before"
        " you save. If you did that already, leave the description out."
    ),
    "leads": (
        "Read the pages that can tell what the work is, with read_web_page, and then"
        " say what it is with name_web_work."
    ),
    "no page": (
        "A picture without a page cannot tell what the work is. Search again, with the"
        " words of its title, for a page that tells about it."
    ),
    "no leads": "Try other words, such as only the artist and the subject.",
    "web without artist": (
        "No search of the web had the name that is given here as artist, and Artwall"
        " recognized the user's work in none of the pictures. Unless one of these pages"
        " tells about this very work, or you searched for the artist by another name"
        " already, search the web for words_with_artist next. Leave the artist out only"
        " when you know by now that somebody else made the work."
    ),
    "no web": "Go on without the web.",
    "page not read": "Read a page of another website.",
}

"""The words of French."""

from __future__ import annotations

from artwall.languages.words.parts import LanguageWords, YearWords

WORDS = LanguageWords(
    called="French",
    usual=(
        "le, la, les, de, des, du, et, un, une, est, dans, que, qui, en, sur, pour,"
        " par, avec, au, il, elle, ne, pas, ce, cette, son, sa, ses, se, plus, sont,"
        " l, d, à, nous, leur"
    ),
    by_another={
        "after": "après",
        "assistant": "assistant",
        "circle": "cercle, entourage",
        "copy": "copie",
        "copyist": "copiste",
        "follower": "suiveur, suiveurs",
        "imitator": "imitateur, imitateurs, imitation",
        "manner": "manière, goût de, goût du",
        "pupil": "élève, élèves, disciple, disciples",
        "school": "école",
        "style": "style",
        "workshop": "atelier",
    },
    unsure="attribué, attribuée, attribution, peut-être, probablement",
    elder="l’Ancien, le Vieux, l’Aîné",
    younger="le Jeune",
    nobody="anonyme, inconnu, inconnue, non identifié, non identifiée, artiste",
    beside_nobody="auteur, maître, peintre",
    joining="d, de, du, l, la, le",
    small=(
        "a, au, aux, avec, chez, d, dans, de, des, du, en, entre, et, l, la, le, les,"
        " par, près, sous, sur, un, une"
    ),
    # Not "tableau" and "peinture", which are whole titles with a number after them.
    pictures="",
    untitled="sans titre",
    kinds=(
        "autoportrait, composition, étude, morte, nature, paysage, portrait, scène,"
        " tête, vue"
    ),
    versions={
        "copy": "copie",
        "replica": "réplique",
        "reproduction": "reproduction",
        "sketch": "esquisse, croquis, ébauche",
        "study": "étude",
        "variant": "variante",
        "version": "version",
    },
    numbering="numéro, planche",
    years=YearWords(
        decade="années",
        century="siècle, siècles",
        in_a_year=(
            "en, depuis, circa, anno, année, an, printemps, été, automne,"
            " hiver, janvier, février, mars, avril, mai, juin, juillet, août,"
            " septembre, octobre, novembre, décembre"
        ),
    ),
    without_description=(
        "voir aussi, références, notes, notes et références, sources,"
        " notes et sources, sources et références, bibliographie, annexes,"
        " liens externes, lien externe, articles connexes, article connexe"
    ),
    folders=(
        "ancien, art, artistes, autres, collection, divers, images, nouveau,"
        " œuvres, peintures, photos, privé, tableaux"
    ),
)

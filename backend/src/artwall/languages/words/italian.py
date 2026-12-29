"""The words of Italian."""

from __future__ import annotations

from artwall.languages.words.parts import LanguageWords, YearWords

WORDS = LanguageWords(
    called="Italian",
    usual=(
        "il, lo, la, i, gli, le, di, del, della, dei, delle, che, e, è, un, una,"
        " in, con, per, su, si, sono, da, dal, nel, nella, al, come, non, questo,"
        " questa, l, a, fu, suo, loro"
    ),
    by_another={
        "after": "derivazione da, tratto da",
        "assistant": "aiuto di, aiuto del",
        "circle": "cerchia, ambito",
        "copy": "copia",
        "copyist": "copista",
        "follower": "seguace, seguaci",
        "imitator": "imitatore, imitatori, imitazione",
        "manner": "maniera",
        # Some people are called Discepolo.
        "pupil": "allievo, allievi, discepolo di, discepoli di",
        "school": "scuola",
        "style": "stile",
        "workshop": "bottega",
    },
    unsure="attribuito, attribuita, attribuzione, forse, probabilmente",
    # Palma Vecchio has no article.
    elder="il Vecchio, Vecchio",
    younger="il Giovane, il Giovine, Giovane",
    nobody=(
        "anonimo, anonima, ignoto, ignota, sconosciuto, sconosciuta, artista,"
        " non identificato, non identificata"
    ),
    beside_nobody="autore, autrice, maestro, pittore, pittrice",
    joining="d, da, del, della, di",
    # Not "ai", "su", "ed", and "dei", because of Ai Weiwei, Su Shi, Ed Ruscha, and
    # Agnus Dei, and not "all" and "dell", which are English words.
    small=(
        "agli, al, alla, con, da, dal, degli, del, della, delle, di, e, gli, i, il, in,"
        " la, le, lo, negli, nel, nella, nelle, per, sul, sulla, un, una"
    ),
    pictures="dipinto",
    untitled="senza titolo",
    # Not "studio", which is English for the studio that a work shows.
    kinds=(
        "autoritratto, composizione, morta, natura, paesaggio, ritratto, scena, testa,"
        " veduta, vista"
    ),
    versions={
        "copy": "copia",
        "replica": "replica",
        "reproduction": "riproduzione",
        "sketch": "bozzetto, schizzo, abbozzo",
        "study": "studio per",
        "variant": "variante",
        "version": "versione",
    },
    numbering="numero, tavola",
    years=YearWords(
        decade="anni, decennio",
        century="secolo, secoli",
        in_a_year=(
            "nel, dal, circa, anno, primavera, estate, autunno, inverno,"
            " gennaio, febbraio, marzo, aprile, maggio, giugno, luglio, agosto,"
            " settembre, ottobre, novembre, dicembre"
        ),
    ),
    without_description=(
        "voci correlate, note, fonti, bibliografia, altri progetti,"
        " collegamenti esterni, collegamento esterno"
    ),
    after_at_the_start="da",
    names_with_it_at_the_start="da Vinci",
    folders=(
        "altri, altro, arte, artisti, dipinti, foto, immagini, nuovo, opere,"
        " privato, quadri, varie, vecchio"
    ),
)

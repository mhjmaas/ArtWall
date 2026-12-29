"""The words of Spanish."""

from __future__ import annotations

from artwall.languages.words.parts import LanguageWords, YearWords

WORDS = LanguageWords(
    called="Spanish",
    usual=(
        "el, la, los, las, de, del, y, que, en, un, una, es, por, con, para, se,"
        " su, sus, al, lo, como, más, está, son, no, este, esta, pero, sobre, a,"
        " entre, nos, cuando, fue, ya, muy"
    ),
    by_another={
        "after": "según, a partir de, a partir del",
        "assistant": "ayudante",
        "circle": "círculo, entorno",
        "copy": "copia",
        "copyist": "copista",
        "follower": "seguidor, seguidores",
        "imitator": "imitador, imitadores, imitación",
        # Some people are called Manera.
        "manner": "manera de, manera del",
        "pupil": "discípulo, discípulos, alumno, alumnos",
        "school": "escuela",
        "style": "estilo",
        "workshop": "taller",
    },
    unsure="atribuido, atribuida, atribución, posiblemente, probablemente",
    elder="el Viejo",
    younger="el Joven, el Mozo",
    nobody=(
        "anónimo, anónima, desconocido, desconocida, artista, no identificado,"
        " no identificada"
    ),
    beside_nobody="autor, autora, maestro, pintor, pintora",
    joining="de, dela, del, el, la, y",
    small=(
        "a, al, bajo, con, de, del, desde, el, en, entre, la, las, los, para, por,"
        " sobre, un, una, unas, unos, y"
    ),
    # Not "pintura", which is a whole title with a number after it.
    pictures="cuadro",
    untitled="sin título",
    # Not "estudio", which is also the studio that a work shows.
    kinds=(
        "autorretrato, bodegón, cabeza, composición, escena, muerta, naturaleza,"
        " paisaje, retrato, vista"
    ),
    versions={
        "copy": "copia",
        "replica": "réplica",
        "reproduction": "reproducción",
        "sketch": "boceto, bosquejo, esbozo",
        "study": "estudio para",
        "variant": "variante",
        "version": "versión",
    },
    numbering="número, lámina",
    years=YearWords(
        decade="años, década de, decenio de",
        century="siglo, siglos",
        in_a_year=(
            "en, desde, circa, anno, año, enero de, febrero de, marzo de, abril"
            " de, mayo de, junio de, julio de, agosto de, septiembre de, octubre"
            " de, noviembre de, diciembre de"
        ),
    ),
    without_description=(
        "véase también, referencias, notas, notas y referencias,"
        " referencias y notas, fuentes, bibliografía, enlaces externos,"
        " enlace externo"
    ),
    folders=(
        "arte, artistas, cuadros, fotos, imágenes, nuevo, obras, otros,"
        " pinturas, privado, varios, viejo"
    ),
)

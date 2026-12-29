"""The words of Dutch."""

from __future__ import annotations

from artwall.languages.words.parts import LanguageWords, Writing, YearWords

WORDS = LanguageWords(
    called="Dutch",
    usual=(
        "de, het, een, en, in, is, zijn, was, dat, die, op, te, met, voor, niet,"
        " aan, er, om, ook, als, bij, door, naar, uit, maar, hij, ik, je, deze, dit,"
        " wordt, over, heeft, ze, hun, nog"
    ),
    by_another={
        "after": "naar",
        "assistant": "assistent",
        "circle": "omgeving, kring van, kring rond, kring rondom",
        "copy": "kopie",
        "copyist": "kopiist",
        "follower": "navolger, navolgers, volgeling",
        "imitator": "nabootser, nabootsing, navolging, imitatie",
        "manner": "manier, trant van",
        "pupil": "leerling, leerlingen",
        "school": "school",
        "style": "stijl van",
        "workshop": "werkplaats, atelier",
    },
    unsure="toegeschreven, mogelijk, waarschijnlijk, vermoedelijk",
    elder="de oude, de oudere",
    younger="de jonge, de jongere",
    nobody=(
        "anoniem, anonieme, onbekend, onbekende, ongeïdentificeerd, ongeïdentificeerde,"
        " niet geïdentificeerd, kunstenaar, kunstenares"
    ),
    beside_nobody="maker, meester, schilder, schilderes",
    joining="de, den, der, op, t, ten, ter, van",
    small="aan, bij, de, een, en, het, in, met, naar, op, t, te, uit, van, voor",
    pictures="schilderij",
    untitled="zonder titel",
    kinds=(
        "compositie, gezicht, hoofd, kop, landschap, portret, scène, stilleven,"
        " studie, zelfportret"
    ),
    versions={
        "copy": "kopie",
        "replica": "replica",
        "reproduction": "reproductie",
        "sketch": "schets",
        "study": "studie",
        "variant": "variant",
        "version": "versie",
    },
    numbering="nr, nummer",
    years=YearWords(
        decade="jaren",
        century="eeuw, eeuwse, eeuwen",
        in_a_year=(
            "in, uit, sinds, sedert, circa, ca, anno, jaar, voorjaar, zomer,"
            " najaar, herfst, winter, januari, februari, maart, april, mei,"
            " juni, juli, augustus, september, oktober, november, december"
        ),
    ),
    without_description=(
        "zie ook, referenties, noten, voetnoten, noten en referenties, bronnen,"
        " bronnen en noten, bronnen en referenties, literatuur, bibliografie,"
        " externe links, externe link, externe koppelingen"
    ),
    folders=(
        "afbeelding, afbeeldingen, andere, bestanden, collectie, diversen,"
        " foto, foto’s, kunst, kunstenaar, kunstenaars, map, muur, nieuw,"
        " nieuwe, oud, oude, overig, overige, privé, schilderij, schilderijen,"
        " verzameling, werk, werken"
    ),
    writing=Writing(
        on_a_label="without “ik” or “je”",
        to_the_user="with “ik” and “je”, never “u”",
        marks=("“", "”"),
        translating="vertaling, vertalingen, vertaald, vertaalde, vertaal, vertalen",
        announcing=(
            "hier is, hier volgt, hieronder, ik heb, ik, sorry,"
            " helaas, opmerking, zoals gevraagd, natuurlijk, zeker"
        ),
    ),
)

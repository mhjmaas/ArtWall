"""The words of Dutch."""

from __future__ import annotations

from artwall.languages.words.parts import LanguageWords

WORDS = LanguageWords(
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
    without_description=(
        "zie ook, referenties, noten, voetnoten, noten en referenties, bronnen,"
        " bronnen en noten, bronnen en referenties, literatuur, bibliografie,"
        " externe links, externe link, externe koppelingen"
    ),
)

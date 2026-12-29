"""The words of German."""

from __future__ import annotations

from artwall.languages.words.parts import LanguageWords, YearWords

WORDS = LanguageWords(
    called="German",
    usual=(
        "der, die, das, und, ist, ein, eine, einen, einem, den, dem, des, mit, im,"
        " in, auf, zu, nicht, sich, auch, es, er, sie, als, an, für, wie, aus, nach,"
        " bei, sind, ich, wird, hat, noch, vom"
    ),
    by_another={
        "after": "nach",
        "assistant": "Assistent, Werkstattmitarbeiter",
        "circle": "Umkreis, Umfeld, Kreis des, Kreis von, Kreis um",
        "copy": "Kopie",
        "copyist": "Kopist",
        "follower": "Nachfolger",
        "imitator": "Nachahmer, Nachahmung",
        "manner": "Manier, Art des, Art von",
        # Many people are called Schüler, and some Art.
        "pupil": "Schüler des, Schüler von",
        "school": "Schule",
        "style": "Stil des, Stil von",
        "workshop": "Werkstatt",
    },
    unsure=("zugeschrieben, Zuschreibung, möglicherweise, wahrscheinlich, vermutlich"),
    elder="der Ältere, der Aeltere, die Ältere, d. Ä.",
    younger="der Jüngere, der Juengere, die Jüngere, d. J.",
    nobody=(
        "anonym, anonymer, anonyme, Anonymus, unbekannt, unbekannter, unbekannte,"
        " unbekanntes, nicht identifiziert, nicht identifizierter, Künstler, Künstlerin"
    ),
    beside_nobody="Maler, Malerin, Meister",
    joining="der, von, zu",
    small=(
        "am, an, auf, aus, bei, beim, das, dem, den, der, des, die, durch, ein, eine,"
        " einem, einen, einer, eines, im, in, mit, nach, und, unter, vom, von, vor,"
        " zu, zum, zur"
    ),
    pictures="Bild, Gemälde",
    untitled="ohne Titel",
    kinds=(
        "Ansicht, Bildnis, Komposition, Kopf, Landschaft, Porträt, Selbstbildnis,"
        " Selbstporträt, Stillleben, Stilleben, Studie, Szene"
    ),
    versions={
        "copy": "Kopie",
        "replica": "Replik",
        "reproduction": "Reproduktion",
        "sketch": "Skizze, Entwurf",
        "study": "Studie",
        "variant": "Variante",
        "version": "Fassung",
    },
    numbering="Nr, Nummer",
    years=YearWords(
        decade="Jahren, Jahre",
        century="Jahrhundert, Jahrhunderts, Jahrhunderte",
        in_a_year=(
            "in, seit, circa, ca, anno, Jahr, Jahre, Frühjahr, Sommer, Herbst,"
            " Winter, Januar, Februar, März, April, Mai, Juni, Juli, August,"
            " September, Oktober, November, Dezember"
        ),
    ),
    without_description=(
        "siehe auch, Einzelnachweise, Anmerkungen, Anmerkungen und Einzelnachweise,"
        " Einzelnachweise und Anmerkungen, Fußnoten, Belege, Quellen, Literatur,"
        " Literatur und Quellen, Quellen und Literatur, Weblinks, Weblink"
    ),
    folders=(
        "alt, andere, Bild, Bilder, Fotos, Gemälde, Künstler, Kunst, neu,"
        " privat, Sammlung, sonstige, Verschiedenes, Werke"
    ),
)

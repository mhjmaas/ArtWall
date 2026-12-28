"""Names of artists as files and sources have them in six languages: which are of the
same artist, which are of two, and which say that nobody knows the artist."""

from __future__ import annotations

from itertools import combinations

BY_ANOTHER = {
    "en": (
        "follower of Rembrandt",
        "after Rembrandt",
        "copy after Rembrandt",
        "workshop of Rembrandt",
    ),
    "nl": (
        "navolger van Rembrandt",
        "naar Rembrandt",
        "kopie naar Rembrandt",
        "werkplaats van Rembrandt",
    ),
    "de": (
        "Nachfolger von Rembrandt",
        "nach Rembrandt",
        "Kopie nach Rembrandt",
        "Werkstatt Rembrandts, Rembrandt",
    ),
    "fr": (
        "suiveur de Rembrandt",
        "d’après Rembrandt",
        "copie d'après Rembrandt",
        "atelier de Rembrandt",
    ),
    "es": (
        "seguidor de Rembrandt",
        "según Rembrandt",
        "copia de Rembrandt",
        "taller de Rembrandt",
    ),
    "it": (
        "seguace di Rembrandt",
        "copia da Rembrandt",
        "copista di Rembrandt",
        "bottega di Rembrandt",
    ),
}
"""A follower, a copy, and a workshop: Rembrandt made none of these."""

ATTRIBUTED = {
    "en": "attributed to Rembrandt",
    "nl": "toegeschreven aan Rembrandt",
    "de": "Rembrandt zugeschrieben",
    "fr": "attribué à Rembrandt",
    "es": "atribuido a Rembrandt",
    "it": "attribuito a Rembrandt",
}

THE_ELDER = {
    "en": "Pieter Bruegel the Elder",
    "nl": "Pieter Bruegel de Oude",
    "de": "Pieter Bruegel der Ältere",
    "fr": "Pieter Bruegel l’Ancien",
    "es": "Pieter Bruegel el Viejo",
    "it": "Pieter Bruegel il Vecchio",
}
THE_YOUNGER = {
    "en": "Pieter Bruegel the Younger",
    "nl": "Pieter Bruegel de Jonge",
    "de": "Pieter Bruegel der Jüngere",
    "fr": "Pieter Bruegel le Jeune",
    "es": "Pieter Bruegel el Joven",
    "it": "Pieter Bruegel il Giovane",
}

NOBODY = {
    "en": ("Unknown", "Anonymous", "Unknown artist", "Unknown author"),
    "nl": ("Onbekend", "anoniem", "Onbekende kunstenaar", "Anonieme meester"),
    "de": ("unbekannt", "Anonym", "Unbekannter Künstler", "Unbekannter Meister"),
    "fr": ("anonyme", "Inconnu", "Artiste inconnu", "Peintre non identifié"),
    "es": ("anónimo", "Desconocido", "Artista desconocida", "Autor anónimo"),
    "it": ("ignoto", "Anonimo", "Artista sconosciuto", "Pittore ignoto"),
}

DA_VINCI = (
    "Leonardo da Vinci",
    "da Vinci, Leonardo",
    "Vinci, Leonardo da",
    "da Vinci Leonardo",
    "Leonardo Da Vinci (Italian, 1452–1519)",
    "LEONARDO DA VINCI",
    "attribuito a Leonardo da Vinci",
    "Leonardo Vinci",
    "da Vinci",
    "Da Vinci",
)
"""Whose name has the Italian word for "after"."""

SAME = (
    # Written in another order, or shorter.
    ("Bruegel de Oude, Pieter", "Pieter Bruegel the Elder"),
    ("Pieter Bruegel, l'Ancien", "Pieter Bruegel de Oude"),
    ("Bruegel, Pieter, de Oude", "Pieter Bruegel de Oude"),
    ("Holbein der Jüngere", "Hans Holbein the Younger"),
    ("Lucas Cranach d. Ä.", "Lucas Cranach the Elder"),
    ("Cranach, Lucas d.J.", "Lucas Cranach der Jüngere"),
    ("Pieter Bruegel de Oude", "Pieter Bruegel"),
    ("Palma il Vecchio", "Jacopo Palma il Vecchio"),
    ("Palma Vecchio", "Palma il Vecchio"),
    ("Herrera el Mozo", "Francisco de Herrera el Mozo"),
    ("Herrera el Mozo", "Herrera el Joven"),
    # The same follower in two languages.
    ("navolger van Rembrandt", "Follower of Rembrandt"),
    ("Umkreis des Rembrandt", "Circle of Rembrandt"),
    ("Rembrandt, naar", "d’après Rembrandt"),
    ("Rembrandt (toegeschreven aan)", "Rembrandt van Rijn"),
    ("vermutlich Rembrandt", "forse Rembrandt"),
    ("Bruegel de Oude Pieter", "Pieter Bruegel de Oude"),
    # With more about the artist between parentheses.
    ("Pieter Bruegel the Elder (Netherlandish)", "Pieter Bruegel de Oude"),
    ("Hans Holbein the Younger (German)", "Hans Holbein der Jüngere"),
    ("Lucas Cranach (der Ältere)", "Lucas Cranach the Elder (German, 1472–1553)"),
    ("Vincent van Gogh (Dutch, 1853-1890)", "Vincent van Gogh (Netherlands)"),
    ("Palma Vecchio (Jacopo Negretti)", "Jacopo Palma il Vecchio"),
    ("Palma (Negretti), Jacopo", "Jacopo Palma"),
    # An Italian copy after an artist.
    ("da Rembrandt", "after Rembrandt"),
    ("da Rembrandt", "Rembrandt, da"),
    *combinations(DA_VINCI, 2),
    ("Pietro da Cortona", "da Cortona"),
    ("Maria da Silva", "da Silva, Maria"),
    # Names that contain such a word.
    ("Enrique Santos Discépolo", "Discépolo"),
    ("Taller", "TALLER"),
    ("Jan de Jonge (Dutch, 1600–1650)", "Jan Willem de Jonge (Netherlandish)"),
    ("Jan de Jonge", "Jonge, Jan de"),
    ("Jan de Jonge", "J. de Jonge"),
    ("Jan Willem de Jonge", "J.W. de Jonge"),
    ("Henry Le Jeune", "Le Jeune, Henry"),
    ("Henry Le Jeune", "H. Le Jeune"),
    ("de Jonge", "Jan de Jonge"),
    ("Beniamino Del Vecchio", "Del Vecchio, Beniamino"),
    ("Max Schüler", "M. Schüler"),
    ("Walter Kring", "W. Kring"),
    ("Domenico Manera", "D. Manera"),
    ("Art Spiegelman", "Spiegelman, Art"),
    ("De Stijl", "De Stijl"),
    ("Leonardo da Vinci", "Vinci, Leonardo da"),
    ("Vincent van Gogh", "Vincent von Gogh"),
    ("Joachim von Sandrart", "Sandrart, Joachim von"),
    ("Jacques-Louis David", "David, Jacques-Louis"),
    ("Georges de La Tour", "La Tour, Georges de"),
    ("Bernard van Orley", "Orley, Bernard van"),
    ("Jean Dubuffet", "Dubuffet, Jean"),
    ("Andrea del Sarto", "Sarto, Andrea del"),
)

TWO = (
    ("Pieter Bruegel d. Ä.", "Pieter Bruegel the Younger"),
    ("Jan Brueghel de Oude", "Pieter Brueghel de Oude"),
    ("Holbein der Ältere", "Holbein der Jüngere"),
    ("Cranach der Jüngere", "Holbein der Jüngere"),
    ("Palma Vecchio", "Palma il Giovane"),
    ("leerling van Rembrandt", "Rembrandt"),
    ("Schüler von Rembrandt", "Rembrandt"),
    ("Art des Rembrandt", "Rembrandt"),
    ("Umkreis des Rembrandt", "Rembrandt"),
    ("entourage de Rembrandt", "Rembrandt"),
    ("École de Rembrandt", "Rembrandt"),
    ("in de stijl van Rembrandt", "Rembrandt"),
    ("a la manera de Rembrandt", "Rembrandt"),
    ("ambito di Rembrandt", "Rembrandt"),
    ("Rembrandt (Werkstatt)", "Rembrandt"),
    ("Bruegel de Oude, navolger van", "Bruegel de Oude"),
    ("navolger van Rembrandt", "Werkstatt von Rembrandt"),
    ("da Rembrandt", "Rembrandt"),
    ("Da Rembrandt van Rijn", "Rembrandt van Rijn"),
    ("Rembrandt, da", "Rembrandt"),
    ("da Leonardo da Vinci", "Leonardo da Vinci"),
    ("a la manera del Bosco", "El Bosco"),
    ("a partir del Bosco", "El Bosco"),
    ("dans le goût du Greco", "El Greco"),
    ("assistent van Rembrandt", "Rembrandt"),
    ("imitatie van Rembrandt", "Rembrandt"),
    ("Nachahmung von Rembrandt", "Rembrandt"),
    ("imitación de Rembrandt", "Rembrandt"),
    ("imitators of Rembrandt", "Rembrandt"),
    ("pupils of Rembrandt", "Rembrandt"),
    ("discepolo di Rembrandt", "Rembrandt"),
    # Names that contain such a word.
    ("Jan de Jonge", "Jan Steen"),
    ("Jan Willem de Jonge", "Jan Willem Pieneman"),
    ("Jan de Jonge", "Willem de Jonge"),
    ("Henry Le Jeune", "Henry Moore"),
    ("Max Schüler", "Max Ernst"),
    ("Walter Kring", "Walter Crane"),
    ("Domenico Manera", "Domenico Tiepolo"),
    ("Art Spiegelman", "Art Green"),
    ("Beniamino Del Vecchio", "Beniamino Cellini"),
    ("Leonardo da Vinci", "Leonardo da Pistoia"),
)

NAMES = (
    "The Master of the Female Half-Lengths",
    "Meister Bertram",
    "Meester van Alkmaar",
    "Anna Maler",
    "Meister",
    "Schilder",
    "Jan de Schilder",
    "Anonymous Bosch",
    "Rembrandt",
    "Non",
)
"""Who is somebody, although a part of the name says otherwise in some language."""

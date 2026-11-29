"""Rendu 2D des diagrammes de tresse et export PNG.

Le dessin est écrit une seule fois dans `dessiner()`. Deux « backends »
très petits permettent de dessiner soit sur un Canvas Tkinter (affichage),
soit dans un tampon de pixels RGB (export PNG). L'encodeur PNG est écrit en
pur Python : aucune dépendance externe n'est nécessaire.
"""

from __future__ import annotations

import html
import math
import struct
import zlib
from typing import Iterable, List, Sequence, Tuple

# Paramètres géométriques, en pixels pour une échelle de 1.
PAS = 46  # hauteur d'un croisement
MARGE = 26
HAUT = 18
LARGEUR_PAR_BRIN = 52
EPAISSEUR = 5
COULEUR_CONTOUR = "#2b2b2b"
COULEUR_FOND = "#ffffff"

Point = Tuple[float, float]
Couleur = str


def dimensions(
    brins: int, nb_lignes: int, echelle: float = 1.0, base: float = 0.0
) -> Tuple[int, int]:
    """Taille totale (largeur, hauteur) d'un diagramme."""
    largeur = int((2 * MARGE + brins * LARGEUR_PAR_BRIN) * echelle)
    hauteur = int((HAUT + nb_lignes * PAS + base) * echelle)
    return largeur, hauteur


def x_emplacement(
    j: int, brins: int, largeur: float, echelle: float = 1.0
) -> float:
    """Abscisse du centre de l'emplacement `j`."""
    marge = MARGE * echelle
    return marge + (j + 0.5) * (largeur - 2 * marge) / brins


def y_ligne(rang: int, echelle: float = 1.0) -> Tuple[float, float]:
    """Bornes verticales de la ligne (croisement) `rang`."""
    haut = HAUT * echelle
    return haut + rang * PAS * echelle, haut + (rang + 1) * PAS * echelle


def _rgb(couleur: Couleur) -> Tuple[int, int, int]:
    hexa = couleur.lstrip("#")
    return (int(hexa[0:2], 16), int(hexa[2:4], 16), int(hexa[4:6], 16))


def _interp(a: Point, b: Point, t: float) -> Point:
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)


def _trait(
    backend, points: Sequence[Point], couleur: Couleur, largeur: float, echelle: float
) -> None:
    """Trace un brin avec un contour sombre pour séparer les croisements."""
    if len(points) < 2:
        return
    backend.ligne(points, COULEUR_CONTOUR, largeur + 2 * echelle)
    backend.ligne(points, couleur, largeur)


class CanvasBackend:
    """Backend de dessin pour un Canvas Tkinter."""

    def __init__(self, canvas) -> None:
        self.canvas = canvas

    def ligne(
        self, points: Iterable[Point], couleur: Couleur, largeur: float
    ) -> None:
        aplati = [coordonnee for point in points for coordonnee in point]
        if len(aplati) < 4:
            return
        self.canvas.create_line(
            *aplati,
            fill=couleur,
            width=max(1, int(round(largeur))),
            capstyle="round",
            joinstyle="round",
        )

    def disque(
        self,
        x: float,
        y: float,
        rayon: float,
        couleur: Couleur,
        contour: Couleur | None = None,
        epaisseur: float = 1,
    ) -> None:
        options = {
            "fill": couleur,
            "outline": contour if contour else "",
            "width": max(0, int(round(epaisseur))),
        }
        self.canvas.create_oval(
            x - rayon, y - rayon, x + rayon, y + rayon, **options
        )

    def cercle(
        self, x: float, y: float, rayon: float, couleur: Couleur, epaisseur: float = 2
    ) -> None:
        self.canvas.create_oval(
            x - rayon,
            y - rayon,
            x + rayon,
            y + rayon,
            outline=couleur,
            width=max(1, int(round(epaisseur))),
        )

    def texte(
        self, x: float, y: float, chaine: str, couleur: Couleur = "#555555", taille: int = 12
    ) -> None:
        self.canvas.create_text(x, y, text=chaine, fill=couleur, font=("", taille))


class PixelBackend:
    """Backend de dessin dans un tampon RGB (utilisé pour le PNG)."""

    def __init__(
        self, largeur: int, hauteur: int, fond: Couleur = COULEUR_FOND
    ) -> None:
        self.largeur = largeur
        self.hauteur = hauteur
        self.pixels = bytearray(_rgb(fond) * (largeur * hauteur))

    def _point(self, x: float, y: float, couleur: Tuple[int, int, int]) -> None:
        xi, yi = int(round(x)), int(round(y))
        if 0 <= xi < self.largeur and 0 <= yi < self.hauteur:
            index = (yi * self.largeur + xi) * 3
            self.pixels[index : index + 3] = bytes(couleur)

    def disque(
        self,
        x: float,
        y: float,
        rayon: float,
        couleur: Couleur | Tuple[int, int, int],
        contour: Couleur | None = None,
        epaisseur: float = 1,
    ) -> None:
        rgb = _rgb(couleur) if isinstance(couleur, str) else couleur
        r = float(rayon)
        for yi in range(max(0, int(y - r)), min(self.hauteur - 1, int(y + r)) + 1):
            for xi in range(max(0, int(x - r)), min(self.largeur - 1, int(x + r)) + 1):
                if (xi - x) ** 2 + (yi - y) ** 2 <= r * r:
                    self._point(xi, yi, rgb)

    def ligne(
        self, points: Iterable[Point], couleur: Couleur, largeur: float
    ) -> None:
        """Trace des segments avec des bandes horizontales (rapide).

        L'ancienne version empilait des disques le long du segment ; le
        remplacer par une écriture de tranches contiguës accélère fortement
        la génération de collections, sans changer le rendu visible.
        """
        rgb = _rgb(couleur)
        rayon = max(0.5, largeur / 2)
        liste = list(points)
        for a, b in zip(liste, liste[1:]):
            x1, y1 = a
            x2, y2 = b
            dx, dy = x2 - x1, y2 - y1
            if dx == 0 and dy == 0:
                self.disque(x1, y1, rayon, rgb)
                continue
            if dy == 0:
                ymin = ymax = int(round(y1))
                pente = 0.0
                centre_fixe = (x1 + x2) / 2
                demi = abs(dx) / 2 + rayon
            else:
                pente = dx / dy
                demi = rayon * math.sqrt(1.0 + pente * pente)
                ymin = int(math.floor(min(y1, y2) - rayon))
                ymax = int(math.ceil(max(y1, y2) + rayon))
            ymin = max(0, ymin)
            ymax = min(self.hauteur - 1, ymax)
            couleur_rgb = bytes(rgb)
            for y in range(ymin, ymax + 1):
                centre = centre_fixe if dy == 0 else x1 + (y - y1) * pente
                debut = max(0, int(math.floor(centre - demi)))
                fin = min(self.largeur - 1, int(math.ceil(centre + demi)))
                if debut > fin:
                    continue
                index = (y * self.largeur + debut) * 3
                self.pixels[index : index + 3 * (fin - debut + 1)] = (
                    couleur_rgb * (fin - debut + 1)
                )
            # Extrémités arrondies (le centre des croisements reste identique).
            self.disque(x1, y1, rayon, rgb)
            self.disque(x2, y2, rayon, rgb)

    def cercle(
        self, x: float, y: float, rayon: float, couleur: Couleur, epaisseur: float = 2
    ) -> None:
        rgb = _rgb(couleur)
        rayon_interne = max(0.0, rayon - epaisseur / 2)
        rayon_externe = rayon + epaisseur / 2
        pas = max(0.5, epaisseur * 0.4)
        circonference = 2 * math.pi * rayon
        for k in range(max(8, math.ceil(circonference / pas)) + 1):
            angle = 2 * math.pi * k / max(8, math.ceil(circonference / pas))
            self.disque(
                x + rayon_externe * math.cos(angle),
                y + rayon_externe * math.sin(angle),
                max(0.6, epaisseur / 2),
                rgb,
            )
        # On efface l'intérieur pour obtenir un anneau.
        for yi in range(max(0, int(y - rayon)), min(self.hauteur - 1, int(y + rayon)) + 1):
            for xi in range(max(0, int(x - rayon)), min(self.largeur - 1, int(x + rayon)) + 1):
                if (xi - x) ** 2 + (yi - y) ** 2 <= rayon_interne ** 2:
                    self._point(xi, yi, _rgb(COULEUR_FOND))

    def texte(
        self, x: float, y: float, chaine: str, couleur: Couleur = "#555555", taille: int = 12
    ) -> None:
        pass  # pas de texte dans l'export image


def dessiner_croisement(
    backend,
    brins: int,
    position: int,
    dessus: bool,
    positions: Sequence[int],
    couleurs: Sequence[Couleur],
    largeur: float,
    rang: int,
    echelle: float = 1.0,
) -> None:
    """Dessine une seule ligne de croisement à partir d'un état donné.

    `positions[j]` est l'identifiant du brin présent à l'emplacement j avant
    le croisement. Utilisé aussi pour l'aperçu pendant le glisser-déposer.
    """
    if not 0 <= position < brins - 1:
        return
    y0, y1 = y_ligne(rang, echelle)
    epaisseur = max(2.0, EPAISSEUR * echelle)

    # Brins qui ne participent pas au croisement : ligne droite.
    for j in range(brins):
        if j == position or j == position + 1:
            continue
        x = x_emplacement(j, brins, largeur, echelle)
        _trait(backend, [(x, y0), (x, y1)], couleurs[positions[j]], epaisseur, echelle)

    xi = x_emplacement(position, brins, largeur, echelle)
    xj = x_emplacement(position + 1, brins, largeur, echelle)
    gauche, droite = positions[position], positions[position + 1]

    if dessus:
        en_haut = ((xi, y0), (xj, y1))
        couleur_haut = couleurs[gauche]
        en_bas = ((xj, y0), (xi, y1))
        couleur_bas = couleurs[droite]
    else:
        en_haut = ((xj, y0), (xi, y1))
        couleur_haut = couleurs[droite]
        en_bas = ((xi, y0), (xj, y1))
        couleur_bas = couleurs[gauche]

    # Le brin du dessous est interrompu au centre du croisement.
    a, b = en_bas
    ecart = 0.17
    _trait(backend, [_interp(a, b, 0.0), _interp(a, b, 0.5 - ecart)], couleur_bas, epaisseur, echelle)
    _trait(backend, [_interp(a, b, 0.5 + ecart), _interp(a, b, 1.0)], couleur_bas, epaisseur, echelle)
    _trait(backend, list(en_haut), couleur_haut, epaisseur + echelle, echelle)


def dessiner(
    backend,
    brins: int,
    croisements: Sequence,
    largeur: float,
    couleurs: Sequence[Couleur],
    echelle: float = 1.0,
) -> None:
    """Dessine un diagramme de tresse.

    `croisements` est une suite d'objets ayant les attributs `position` et
    `dessus` (voir `modele.Croisement`).
    """
    positions = list(range(brins))
    for rang, croisement in enumerate(croisements):
        dessiner_croisement(
            backend,
            brins,
            croisement.position,
            croisement.dessus,
            positions,
            couleurs,
            largeur,
            rang,
            echelle,
        )
        i = croisement.position
        if 0 <= i < brins - 1:
            positions[i], positions[i + 1] = positions[i + 1], positions[i]


def dessiner_pastilles(
    backend,
    brins: int,
    largeur: float,
    nb_lignes: int,
    positions: Sequence[int],
    couleurs: Sequence[Couleur],
    echelle: float = 1.0,
    base: float = 46.0,
    isoles: Sequence[int] = (),
    selection: int | None = None,
    cible: int | None = None,
) -> List[Tuple[float, float, float, int, int]]:
    """Dessine les pastilles glissables de l'éditeur.

    Les brins non tressés ont un contour orange, la pastille sélectionnée un
    anneau jaune et la cible du glisser un anneau bleu. Renvoie
    (x, y, rayon, emplacement, identifiant_du_brin) pour chaque pastille.
    """
    y = HAUT * echelle + nb_lignes * PAS * echelle + base * echelle / 2
    rayon = 13 * echelle
    resultat: List[Tuple[float, float, float, int, int]] = []
    for j, identifiant in enumerate(positions):
        x = x_emplacement(j, brins, largeur, echelle)
        isoler = identifiant in isoles
        backend.disque(
            x,
            y,
            rayon,
            couleurs[identifiant],
            contour="#e07a00" if isoler else COULEUR_CONTOUR,
            epaisseur=max(1, (3 if isoler else 2) * echelle),
        )
        if j == selection:
            backend.cercle(x, y, rayon + 5, "#e0a800", 3)
        if j == cible:
            backend.cercle(x, y, rayon + 8, "#0a9fd8", 3)
        resultat.append((x, y, rayon, j, identifiant))
    return resultat


def _chunk(tag: bytes, data: bytes) -> bytes:
    return (
        struct.pack(">I", len(data))
        + tag
        + data
        + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    )


def ecrire_png(chemin: str, largeur: int, hauteur: int, pixels: bytearray) -> None:
    """Écrit une image PNG 8 bits RGB sans dépendance externe."""
    brut = bytearray()
    for y in range(hauteur):
        brut.append(0)  # filtre « None » pour chaque ligne
        brut.extend(pixels[y * largeur * 3 : (y + 1) * largeur * 3])
    contenu = (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", struct.pack(">IIBBBBB", largeur, hauteur, 8, 2, 0, 0, 0))
        + _chunk(b"IDAT", zlib.compress(bytes(brut), 6))
        + _chunk(b"IEND", b"")
    )
    with open(chemin, "wb") as fichier:
        fichier.write(contenu)


def exporter_png(
    modele, chemin: str, couleurs: Sequence[Couleur], echelle: float = 2.0
) -> None:
    """Exporte le panneau droit (motif répété) en PNG."""
    croisements = modele.etats_repetes()
    largeur, hauteur = dimensions(modele.brins, len(croisements), echelle)
    backend = PixelBackend(largeur, hauteur)
    dessiner(backend, modele.brins, croisements, largeur, couleurs, echelle)
    ecrire_png(chemin, largeur, hauteur, backend.pixels)


def _fmt(valeur: float) -> str:
    return f"{float(valeur):.2f}"


class SvgBackend:
    """Backend de dessin produisant un document SVG (export vectoriel)."""

    def __init__(self, largeur: float, hauteur: float, fond: Couleur = COULEUR_FOND) -> None:
        self.largeur = largeur
        self.hauteur = hauteur
        self.elements = [
            f'<rect width="{_fmt(largeur)}" height="{_fmt(hauteur)}" fill="{fond}"/>'
        ]

    def ligne(
        self, points: Iterable[Point], couleur: Couleur, largeur: float
    ) -> None:
        liste = list(points)
        if len(liste) < 2:
            return
        coordonnees = " ".join(f"{_fmt(x)},{_fmt(y)}" for x, y in liste)
        self.elements.append(
            f'<polyline points="{coordonnees}" fill="none" stroke="{couleur}" '
            f'stroke-width="{_fmt(largeur)}" stroke-linecap="round" '
            f'stroke-linejoin="round"/>'
        )

    def disque(
        self,
        x: float,
        y: float,
        rayon: float,
        couleur: Couleur,
        contour: Couleur | None = None,
        epaisseur: float = 1,
    ) -> None:
        trait = (
            f' stroke="{contour}" stroke-width="{_fmt(epaisseur)}"' if contour else ""
        )
        self.elements.append(
            f'<circle cx="{_fmt(x)}" cy="{_fmt(y)}" r="{_fmt(rayon)}" '
            f'fill="{couleur}"{trait}/>'
        )

    def cercle(
        self, x: float, y: float, rayon: float, couleur: Couleur, epaisseur: float = 2
    ) -> None:
        self.elements.append(
            f'<circle cx="{_fmt(x)}" cy="{_fmt(y)}" r="{_fmt(rayon)}" '
            f'fill="none" stroke="{couleur}" stroke-width="{_fmt(epaisseur)}"/>'
        )

    def texte(
        self, x: float, y: float, chaine: str, couleur: Couleur = "#555555", taille: int = 12
    ) -> None:
        self.elements.append(
            f'<text x="{_fmt(x)}" y="{_fmt(y)}" fill="{couleur}" '
            f'font-size="{taille}" text-anchor="middle" '
            f'font-family="sans-serif">{html.escape(chaine)}</text>'
        )

    def contenu(self) -> str:
        entete = (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            f'<svg xmlns="http://www.w3.org/2000/svg" '
            f'width="{_fmt(self.largeur)}" height="{_fmt(self.hauteur)}" '
            f'viewBox="0 0 {_fmt(self.largeur)} {_fmt(self.hauteur)}">\n'
        )
        return entete + "\n".join("  " + element for element in self.elements) + "\n</svg>\n"


def exporter_svg(
    modele, chemin: str, couleurs: Sequence[Couleur], echelle: float = 1.0
) -> None:
    """Exporte le panneau droit (motif répété) en SVG."""
    croisements = modele.etats_repetes()
    largeur, hauteur = dimensions(modele.brins, len(croisements), echelle)
    backend = SvgBackend(largeur, hauteur)
    dessiner(backend, modele.brins, croisements, largeur, couleurs, echelle)
    with open(chemin, "w", encoding="utf-8") as fichier:
        fichier.write(backend.contenu())

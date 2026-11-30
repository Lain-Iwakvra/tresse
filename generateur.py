"""Génération automatique d'une collection d'images de tresses.

Pour n brins et q étapes, on énumère tous les mots réduits (suite de
croisements sans annulation immédiate).  Sont écartés les motifs où deux
croisements s'annulent, y compris à la jonction entre deux répétitions ou
à travers des croisements indépendants qui commutent.  On ne conserve que les
motifs où chaque brin participe à au moins un croisement et dont la fermeture
ne forme qu'un seul composant.  Les motifs sont rangés par famille de croisements
(mêmes positions, variantes de dessus/dessous).  Dans chaque famille, les
motifs qui ne diffèrent que par un décalage, un miroir ou un sens de lecture
sont considérés comme identiques, tout comme les images finalement identiques.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterator, Sequence

import rendu
from modele import COULEURS, N_MAX, N_MIN, REP_MAX, REP_MIN, Croisement, ErreurMotif, Modele

LIMITE_DEFAUT = 200_000


class ErreurGenerateur(ValueError):
    """Paramètres ou volume de génération invalides."""


@dataclass
class Statistiques:
    """Compteurs renvoyés par :func:`generer_collection`."""

    candidats: int = 0
    retenus: int = 0
    equivalents: int = 0
    annules: int = 0
    familles: int = 0
    doublons: int = 0
    ecrits: int = 0


def valider_parametres(brins: int, etapes: int, repetitions: int) -> None:
    """Vérifie les bornes acceptées par l'interface."""
    if not N_MIN <= brins <= N_MAX:
        raise ErreurGenerateur(
            f"Le nombre de brins doit être compris entre {N_MIN} et {N_MAX}."
        )
    if etapes < 1:
        raise ErreurGenerateur("Le nombre d'étapes doit être au moins 1.")
    if not REP_MIN <= repetitions <= REP_MAX:
        raise ErreurGenerateur(
            f"Les répétitions doivent être comprises entre {REP_MIN} et {REP_MAX}."
        )


def est_possible(brins: int, etapes: int) -> bool:
    """Un seul composant exige au moins n-1 croisements et la bonne parité."""
    return etapes >= brins - 1 and (etapes - (brins - 1)) % 2 == 0


def estimation(brins: int, etapes: int) -> int:
    """Nombre de mots réduits de longueur ``etapes``."""
    if etapes < 1:
        return 0
    return 2 * (brins - 1) * (2 * (brins - 1) - 1) ** (etapes - 1)


def motifs_reduits(brins: int, etapes: int) -> Iterator[tuple[Croisement, ...]]:
    """Énumère les suites de croisements sans annulation immédiate.

    Un croisement suivant ne peut pas être le inverse du précédent au même
    endroit : le modèle de l'application supprimerait immédiatement une telle
    paire.  L'énumération est en profondeur pour rester légère en mémoire.
    """
    if etapes < 1:
        return

    def parcourir(
        restant: int, prefixe: tuple[Croisement, ...]
    ) -> Iterator[tuple[Croisement, ...]]:
        if restant == 0:
            yield prefixe
            return
        for position in range(brins - 1):
            for dessus in (True, False):
                if (
                    prefixe
                    and prefixe[-1].position == position
                    and prefixe[-1].dessus != dessus
                ):
                    continue
                yield from parcourir(
                    restant - 1, prefixe + (Croisement(position, dessus),)
                )

    yield from parcourir(etapes, ())


def est_retenu(modele: Modele) -> bool:
    """Filtre demandé : aucun brin isolé et une seule composante fermée."""
    return not modele.brins_non_tresses() and len(modele.composants_fermes()) == 1


def contient_annulation(
    motif: Sequence[Croisement], repetitions: int = 1
) -> bool:
    """Vrai si deux croisements s'annulent dans la tresse répétée.

    On détecte les paires σ_i / σ_i⁻¹ adjacentes, y compris à la frontière
    entre deux répétitions, mais aussi celles séparées par des croisements
    sur des paires de brins disjointes (qui commutent avec σ_i).
    """
    if repetitions < 1 or not motif:
        return False

    suite = list(motif) * repetitions
    derniere: dict[tuple[int, bool], int] = {}
    bloquant: dict[int, int] = {}
    for index, croisement in enumerate(suite):
        position = croisement.position
        inverse = (position, not croisement.dessus)
        if inverse in derniere and bloquant.get(position, -1) < derniere[inverse]:
            return True
        derniere[(position, croisement.dessus)] = index
        # Un croisement en position p ne commute pas avec p-1 ni p+1.
        for voisine in (position - 1, position + 1):
            bloquant[voisine] = index
    return False


def cle_canonique(motif: Sequence[Croisement]) -> tuple[tuple[int, int], ...]:
    """Clé unique d'une tresse à rotation, miroir et lecture à l'envers près.

    On compare les variantes suivantes, chacune déclinée en toutes ses
    rotations cycliques : motif initial, miroir (inversion de ``dessus``),
    lecture à l'envers (ordre inversé) et les deux à la fois.  La plus petite
    variante sert de représentant commun.
    """
    base = tuple((croisement.position, int(croisement.dessus)) for croisement in motif)
    if not base:
        return ()

    variantes = []
    for sens_inverse in (False, True):
        for miroir in (False, True):
            suite = base
            if sens_inverse:
                suite = tuple(reversed(suite))
            if miroir:
                suite = tuple((position, 1 - dessus) for position, dessus in suite)
            for decalage in range(len(suite)):
                variantes.append(suite[decalage:] + suite[:decalage])
    return min(variantes)


def cle_famille(motif: Sequence[Croisement]) -> tuple[int, ...]:
    """Clé de famille : positions des croisements, à rotation et sens près.

    Le miroir n'influe pas sur les positions, donc il ne change pas la famille.
    Deux motifs qui ont les mêmes croisements mais des dessus/dessous différents
    partagent cette clé.
    """
    positions = tuple(croisement.position for croisement in motif)
    if not positions:
        return ()
    variantes = []
    for sens_inverse in (False, True):
        suite = tuple(reversed(positions)) if sens_inverse else positions
        for decalage in range(len(suite)):
            variantes.append(suite[decalage:] + suite[:decalage])
    return min(variantes)


def generer_collection(
    brins: int,
    etapes: int,
    repetitions: int,
    dossier: str | Path,
    couleurs: Sequence[str] = COULEURS,
    progression: Callable[[int, int], None] | None = None,
    limite: int = LIMITE_DEFAUT,
    dedup: bool = True,
) -> Statistiques:
    """Écrit les PNG des tresses retenues dans ``dossier``.

    Chaque famille de croisements est rangée dans un sous-dossier.  Au sein
    d'une famille, les variantes de dessus/dessous équivalentes par rotation,
    miroir ou lecture à l'envers sont écartées avant tout rendu ; les doublons
    restants sont détectés sur le tampon de pixels.  Les motifs contenant une
    annulation (même entre deux répétitions) sont écartés.
    ``progression(candidats, ecrits)`` est appelée après chaque motif examiné.
    """
    valider_parametres(brins, etapes, repetitions)
    if limite < 1:
        raise ErreurGenerateur("La limite de motifs doit être positive.")

    stats = Statistiques()
    dossier = Path(dossier)
    dossier.mkdir(parents=True, exist_ok=True)

    if not est_possible(brins, etapes):
        return stats

    nombre_estime = estimation(brins, etapes)
    if nombre_estime > limite:
        raise ErreurGenerateur(
            f"Combinaisons estimées : {nombre_estime:,} (limite {limite:,}). "
            "Diminuez le nombre de brins ou d'étapes."
        )

    canoniques: set[tuple[tuple[int, int], ...]] = set()
    vus: set[bytes] = set()
    familles: dict[tuple[int, ...], tuple[int, Path, int]] = {}
    for motif in motifs_reduits(brins, etapes):
        stats.candidats += 1
        modele = Modele(brins=brins, repetitions=repetitions)
        try:
            modele.appliquer_motif(motif)
        except ErreurMotif as erreur:  # ne doit pas arriver, mais reste sûr
            raise ErreurGenerateur(str(erreur)) from erreur

        if contient_annulation(motif, repetitions):
            stats.annules += 1
        elif est_retenu(modele):
            stats.retenus += 1
            cle = cle_canonique(motif)
            if cle in canoniques:
                stats.equivalents += 1
            else:
                canoniques.add(cle)
                cle_famille_motif = cle_famille(motif)
                if cle_famille_motif not in familles:
                    numero_famille = len(familles) + 1
                    croisements_texte = "-".join(
                        str(position) for position in cle_famille_motif
                    )
                    dossier_famille = (
                        dossier
                        / f"famille_{numero_famille:02d}_croisements_{croisements_texte}"
                    )
                    dossier_famille.mkdir(parents=True, exist_ok=True)
                    familles[cle_famille_motif] = (numero_famille, dossier_famille, 0)
                    stats.familles = len(familles)
                numero_famille, dossier_famille, rang = familles[cle_famille_motif]
                croisements = modele.etats_repetes()
                largeur, hauteur = rendu.dimensions(brins, len(croisements))
                image = rendu.PixelBackend(largeur, hauteur)
                rendu.dessiner(image, brins, croisements, largeur, couleurs)
                empreinte = hashlib.sha256(image.pixels).digest()
                if dedup and empreinte in vus:
                    stats.doublons += 1
                else:
                    vus.add(empreinte)
                    nom = (
                        f"b{brins:02d}_q{etapes:02d}_f{numero_famille:02d}"
                        f"_{rang + 1:03d}.png"
                    )
                    rendu.ecrire_png(
                        str(dossier_famille / nom), largeur, hauteur, image.pixels
                    )
                    rang += 1
                    familles[cle_famille_motif] = (
                        numero_famille, dossier_famille, rang
                    )
                    stats.ecrits += 1

        if progression is not None:
            progression(stats.candidats, stats.ecrits)

    return stats

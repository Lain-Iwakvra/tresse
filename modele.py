"""Modèle de données d'un motif de tresse.

Un motif est une suite de croisements entre brins adjacents. Chaque
croisement échange deux brins voisins : l'un passe au-dessus, l'autre
au-dessous. Ce module ne dépend pas de l'interface graphique.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional

N_MIN, N_MAX = 2, 12
REP_MIN, REP_MAX = 1, 12

# Palette de 12 couleurs distinctes (une couleur par brin).
COULEURS = [
    "#e41a1c",  # rouge
    "#377eb8",  # bleu
    "#4daf4a",  # vert
    "#984ea3",  # violet
    "#ff7f00",  # orange
    "#a65628",  # brun
    "#f781bf",  # rose
    "#1b9e77",  # turquoise
    "#d95f02",  # orange foncé
    "#7570b3",  # lavande
    "#e7298a",  # magenta
    "#66a61e",  # olive
]


class ErreurMotif(ValueError):
    """Erreur de validation d'un motif."""


@dataclass(frozen=True)
class Croisement:
    """Échange des brins aux emplacements `position` et `position + 1`.

    `dessus` vaut True lorsque le brin initialement à gauche passe au-dessus.
    """

    position: int
    dessus: bool


class Modele:
    """État éditable : nombre de brins, motif et nombre de répétitions."""

    def __init__(self, brins: int = 4, repetitions: int = 4) -> None:
        self.brins = 0
        self.repetitions = 0
        self.motif: List[Croisement] = []
        self._positions: List[int] = []
        self.annulations_recentes = 0
        self._initialiser(brins, repetitions)

    # ------------------------------------------------------------------ init
    def _initialiser(self, brins: int, repetitions: int) -> None:
        if (
            not isinstance(brins, int)
            or isinstance(brins, bool)
            or not N_MIN <= brins <= N_MAX
        ):
            raise ErreurMotif(
                f"Le nombre de brins doit être compris entre {N_MIN} et {N_MAX}."
            )
        if (
            not isinstance(repetitions, int)
            or isinstance(repetitions, bool)
            or not REP_MIN <= repetitions <= REP_MAX
        ):
            raise ErreurMotif(
                f"Le nombre de répétitions doit être compris entre {REP_MIN} et {REP_MAX}."
            )
        self.brins = brins
        self.repetitions = repetitions
        self.motif = []
        self._positions = list(range(brins))
        self.annulations_recentes = 0

    def changer_brins(self, brins: int) -> None:
        """Change le nombre de brins et vide le motif."""
        self._initialiser(brins, self.repetitions)

    # --------------------------------------------------------------- édition
    @property
    def positions(self) -> List[int]:
        """Identifiants des brins par emplacement, après application du motif."""
        return list(self._positions)

    def deplacer(
        self, source: int, cible: int, passe_dessus: bool = True
    ) -> bool:
        """Déplace un brin vers un autre emplacement en croisant les brins sur son chemin.

        Un déplacement de plusieurs emplacements génère une suite de
        croisements consécutifs : le brin déplacé passe au-dessus (ou au-dessous)
        de chaque brin rencontré, dans l'ordre du trajet.

        Les croisements qui s'annulent mutuellement (σ_i suivi de σ_i⁻¹, c'est-
        à-dire un brin qui revient sur ses pas sans nouer les autres brins)
        sont supprimés : le trajet reste alors une ligne droite. Le nombre de
        croisements ainsi retirés est dans `annulations_recentes`.

        Renvoie False si les emplacements sont identiques ou hors limites.
        """
        if not (0 <= source < self.brins and 0 <= cible < self.brins):
            return False
        if source == cible:
            return False
        self.annulations_recentes = 0
        pas = 1 if cible > source else -1
        courant = source
        while courant != cible:
            suivant = courant + pas
            gauche = min(courant, suivant)
            # Le brin déplacé est soit celui de gauche, soit celui de droite.
            dessus = (courant == gauche) if passe_dessus else (courant != gauche)
            self._ajouter_reduit(Croisement(gauche, dessus))
            courant = suivant
        return True

    def _ajouter_reduit(self, croisement: Croisement) -> None:
        """Ajoute un croisement en annulant une paire inverse consécutive."""
        if (
            self.motif
            and self.motif[-1].position == croisement.position
            and self.motif[-1].dessus != croisement.dessus
        ):
            precedent = self.motif.pop()
            i = precedent.position
            self._positions[i], self._positions[i + 1] = (
                self._positions[i + 1],
                self._positions[i],
            )
            self.annulations_recentes += 1
        else:
            self._appliquer(croisement)

    def _appliquer(self, croisement: Croisement) -> None:
        i = croisement.position
        if not 0 <= i < self.brins - 1:
            raise ErreurMotif("Position de croisement invalide.")
        self.motif.append(croisement)
        self._positions[i], self._positions[i + 1] = (
            self._positions[i + 1],
            self._positions[i],
        )

    def annuler(self) -> bool:
        """Retire le dernier croisement. Renvoie False si le motif est vide."""
        if not self.motif:
            return False
        croisement = self.motif.pop()
        i = croisement.position
        self._positions[i], self._positions[i + 1] = (
            self._positions[i + 1],
            self._positions[i],
        )
        return True

    def reinitialiser(self) -> None:
        """Vide le motif et replace les brins dans l'ordre initial."""
        self.motif = []
        self._positions = list(range(self.brins))

    def appliquer_motif(self, croisements) -> None:
        """Remplace le motif courant par une suite de croisements."""
        self.reinitialiser()
        for croisement in croisements:
            self._appliquer(croisement)

    def brins_non_tresses(self) -> List[int]:
        """Identifiants des brins qui ne participent à aucun croisement.

        Ces brins restent des lignes droites : ils ne sont pas intégrés à la
        tresse. Renvoie une liste vide si le motif est vide (rien à analyser).
        """
        if not self.motif:
            return []
        positions = list(range(self.brins))
        utilises = set()
        for croisement in self.motif:
            i = croisement.position
            utilises.add(positions[i])
            utilises.add(positions[i + 1])
            positions[i], positions[i + 1] = positions[i + 1], positions[i]
        return [brin for brin in range(self.brins) if brin not in utilises]

    def composants_fermes(self) -> List[List[int]]:
        """Groupes de brins reliés entre eux lorsqu'on ferme le motif.

        La fermeture relie le bas de la colonne j au haut de la colonne j.
        Les composantes sont donc les cycles de la permutation finale. Une
        composante réduite à un seul brin correspond à une boucle séparée,
        c'est-à-dire un brin qui n'est pas attaché au reste de la tresse.
        """
        visites: set[int] = set()
        composants: List[List[int]] = []
        for depart in range(self.brins):
            if depart in visites:
                continue
            cycle: List[int] = []
            courant = depart
            while courant not in visites:
                visites.add(courant)
                cycle.append(courant)
                courant = self._positions[courant]
            composants.append(cycle)
        return composants

    def brins_detaches(self) -> List[int]:
        """Brins formant une boucle séparée à la fermeture du motif."""
        composants = self.composants_fermes()
        if len(composants) <= 1:
            return []
        return [composant[0] for composant in composants if len(composant) == 1]

    def permutation_finale(self) -> List[int]:
        """Renvoie la permutation des brins après un motif."""
        return self.positions

    def est_ferme(self) -> bool:
        """Vrai si le motif ramène chaque brin à sa position initiale."""
        return self._positions == list(range(self.brins))

    def etats_repetes(
        self, repetitions: Optional[int] = None
    ) -> List[Croisement]:
        """Suite des croisements obtenue en répétant le motif."""
        k = self.repetitions if repetitions is None else repetitions
        if k < 0:
            k = 0
        resultats: List[Croisement] = []
        for _ in range(k):
            resultats.extend(self.motif)
        return resultats

    # --------------------------------------------------------- sérialisation
    def to_dict(self) -> Dict[str, Any]:
        return {
            "version": 1,
            "brins": self.brins,
            "motif": [
                {"position": c.position, "dessus": c.dessus} for c in self.motif
            ],
            "repetitions": self.repetitions,
        }

    @classmethod
    def from_dict(cls, donnees: Any) -> "Modele":
        if not isinstance(donnees, dict):
            raise ErreurMotif("Le fichier doit contenir un objet JSON.")
        if donnees.get("version") != 1:
            raise ErreurMotif("Version de fichier non reconnue (attendu : 1).")
        brins = donnees.get("brins")
        repetitions = donnees.get("repetitions", 4)
        modele = cls(
            brins=brins if isinstance(brins, int) and not isinstance(brins, bool) else -1,
            repetitions=(
                repetitions
                if isinstance(repetitions, int) and not isinstance(repetitions, bool)
                else -1
            ),
        )
        motif = donnees.get("motif")
        if not isinstance(motif, list):
            raise ErreurMotif("Le champ « motif » doit être une liste.")
        for entree in motif:
            if not isinstance(entree, dict):
                raise ErreurMotif("Croisement invalide dans le fichier.")
            position = entree.get("position")
            dessus = entree.get("dessus")
            if (
                not isinstance(position, int)
                or isinstance(position, bool)
                or not 0 <= position < modele.brins - 1
            ):
                raise ErreurMotif("Position de croisement invalide.")
            if not isinstance(dessus, bool):
                raise ErreurMotif("Le sens du croisement doit être un booléen.")
            modele._appliquer(Croisement(position, dessus))
        return modele

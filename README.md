# Tresse

Petit logiciel graphique, sans dépendance externe, pour **composer un motif de
tresse** et visualiser immédiatement le résultat répété plusieurs fois.

L'utilisateur choisit un nombre de brins (2 à 12), chacun ayant sa propre
couleur, puis glisse les brins les uns sur les autres dans le panneau de
gauche. Le panneau de droite affiche le motif répété autant de fois que souhaité.

![Exemple de tresse à 4 brins générée par l'application](exemple/tresse_exemple.png)

## Fonctionnalités

- édition par glisser-déposer, avec déplacement sur **plusieurs brins** à la fois ;
- choix du sens dessus/dessous (case à cocher ou touche **Maj**) ;
- **aperçu en direct** pendant le glisser, avant de relâcher la souris ;
- simplification automatique des aller-retour qui ne nouent rien ;
- **annuler / rétablir** (historique), réinitialisation ;
- sauvegarde et chargement des motifs au format **JSON** ;
- export de la tresse en **PNG** et en **SVG** (encodeurs écrits en Python pur) ;
- détection des **brins non tressés** et des **brins détachés** à la fermeture ;
- onglet **Générateur** produisant une collection complète d'images.

## Installation et lancement

Python **3.9+** suffit. Tkinter est fourni avec Python standard, donc rien à
installer :

```bash
python3 tresse.py
```

## Utilisation de l'éditeur

1. Choisissez le **nombre de brins** (2 à 12) dans la barre du haut.
2. Réglez le **nombre de répétitions** (1 à 12) avec le curseur.
3. Dans le panneau **Motif**, glissez une pastille colorée sur une autre.
   Vous pouvez la déplacer d'une, deux ou trois places : un croisement est créé
   à chaque brin traversé. L'aperçu montre tous les croisements du trajet avant
   de relâcher.
4. La case « brin déplacé passe dessus » définit le sens par défaut. Maintenez
   **Maj** pendant le glisser pour inverser ce sens ; l'aperçu se met à jour dès
   que Maj est pressé, sans bouger la souris.
5. Le panneau **Tresse** affiche le motif répété. Les boutons permettent
   d'annuler, rétablir, réinitialiser, sauvegarder, charger et exporter.

Les croisements qui s'annulent mutuellement (σᵢ puis σᵢ⁻¹ au même endroit) sont
supprimés automatiquement, y compris dans l'aperçu. Deux croisements de même
sens ne sont pas annulés : ils correspondent à un vrai nouage.

### Raccourcis clavier

| Raccourci | Action |
| --- | --- |
| `Ctrl+Z` | Annuler |
| `Ctrl+Y` / `Ctrl+Maj+Z` | Rétablir |
| `Ctrl+S` / `Ctrl+O` | Sauvegarder / charger |
| `Suppr` | Réinitialiser |
| `←` / `→` | Croiser le brin sélectionné avec son voisin |
| `Maj` | Inverser le sens dessus/dessous |

### Analyse

La ligne de statut indique la permutation obtenue après un motif. Le motif est
« fermé » lorsque cette permutation est l'identité : la tresse retrouve alors sa
configuration de départ à chaque répétition.

Le panneau **Analyse** signale deux cas distincts :

- **brins non tressés** : ils ne participent à aucun croisement et restent des
  lignes droites (contour orange dans l'éditeur) ;
- **brins détachés à la fermeture** : en refermant le motif, ils forment une
  boucle séparée du reste de la tresse. Le nombre de composantes du lien est
  affiché.

Ces avertissements n'apparaissent qu'après l'ajout d'un premier croisement.

## Onglet Générateur

Le second onglet produit automatiquement une collection d'images :

1. Indiquez **n** (brins), **q** (étapes du motif) et le **nombre de répétitions**.
2. Choisissez le **dossier de sortie** (créé s'il n'existe pas).
3. Cliquez sur **Générer les images**. La génération tourne en arrière-plan et
   une barre de progression affiche l'avancement.

Le générateur énumère tous les motifs réduits de q croisements, puis applique
les filtres suivants, tous automatiques :

1. suppression des motifs où deux croisements **s'annulent**, y compris à la
   jonction entre deux répétitions ou à travers des croisements indépendants
   qui commutent ;
2. aucun brin isolé et **un seul composant** à la fermeture ;
3. suppression des motifs qui ne diffèrent que par un **décalage cyclique** ;
4. suppression de leurs **miroirs** (inversion dessus/dessous) ;
5. suppression de leur **lecture à l'envers** (ordre inversé) ;
6. suppression finale des images rigoureusement identiques (comparaison du
   tampon de pixels avant écriture).

Les tresses retenues sont réparties en **familles** : une famille regroupe les
motifs qui ont les mêmes positions de croisements (à rotation et sens de lecture
près) et qui ne diffèrent que par le choix dessus/dessous. Chaque famille est
stockée dans son propre sous-dossier de `tresses_generees`, par exemple :

```
tresses_generees/
  famille_01_croisements_0-1/
    b03_q02_f01_001.png
    b03_q02_f01_002.png
  famille_02_croisements_0-1-2/
    b03_q03_f02_001.png
```

Seuls des fichiers **PNG** sont créés. Avec n=3 et q=2, les 8 motifs candidats
donnent **1 famille de 2 variantes**.

Deux conditions sont nécessaires pour obtenir des résultats : `q >= n-1` et `q`
de même parité que `n-1` (une permutation à un seul cycle). Sinon aucun fichier
n'est créé et le message l'explique. Par prudence, un maximum de 200 000 motifs
réduits est autorisé ; réduisez n ou q si le message l'indique.

## Structure du projet

| Fichier | Rôle |
| --- | --- |
| `modele.py` | Données et logique des croisements, sans interface |
| `rendu.py` | Dessin des diagrammes, exports PNG/SVG purs Python |
| `generateur.py` | Énumération, filtres, déduplication et écriture des PNG |
| `tresse.py` | Interface Tkinter, interactions, historique et générateur |
| `exemple/` | Image d'exemple utilisée dans ce README |

## Format JSON

```json
{
  "version": 1,
  "brins": 4,
  "motif": [
    {"position": 0, "dessus": true},
    {"position": 2, "dessus": false}
  ],
  "repetitions": 5
}
```

`position` est l'emplacement du brin de gauche dans le croisement (0 = les deux
premiers brins). `dessus` vaut `true` si le brin de gauche passe au-dessus.

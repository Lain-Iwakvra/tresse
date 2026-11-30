"""Éditeur graphique de motifs de tresse (Tkinter).

Lancement : python3 tresse.py
"""

from __future__ import annotations

import json
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import rendu
from modele import (
    COULEURS,
    N_MAX,
    N_MIN,
    REP_MAX,
    REP_MIN,
    Croisement,
    ErreurMotif,
    Modele,
)

HISTORIQUE_MAX = 200

FOND = "#eef2f7"
CARTE = "#ffffff"
ENCRE = "#1f2d3d"
MUTED = "#6b7c93"
ACCENT = "#3b6ea5"
ACCENT_CLAIR = "#dceaf7"
NAVY = "#16283f"
OK = "#1b7a3d"
ALERTE = "#b35800"


def _contraste(couleur: str) -> str:
    """Texte blanc ou sombre selon la luminosité d'une couleur de brin."""
    r, g, b = (int(couleur[i : i + 2], 16) for i in (1, 3, 5))
    return "#ffffff" if 0.299 * r + 0.587 * g + 0.114 * b < 150 else NAVY


def _appliquer_style() -> None:
    """Configure un thème clair et cohérent pour tous les widgets ttk."""
    style = ttk.Style()
    style.theme_use("clam")
    style.configure(
        ".", background=FOND, foreground=ENCRE, font=("TkDefaultFont", 10)
    )
    style.configure("Card.TFrame", background=CARTE, relief="flat")
    style.configure(
        "Titre.TLabel", background=CARTE, foreground=ENCRE,
        font=("TkDefaultFont", 11, "bold"),
    )
    style.configure(
        "Mut.TLabel", background=CARTE, foreground=MUTED, font=("TkDefaultFont", 9)
    )
    style.configure(
        "Pied.TLabel", background=FOND, foreground=MUTED, font=("TkDefaultFont", 9)
    )
    style.configure(
        "Etiquette.TLabel", background=FOND, foreground=ENCRE,
        font=("TkDefaultFont", 10, "bold"),
    )
    style.configure(
        "Valeur.TLabel", background=CARTE, foreground=ACCENT,
        font=("TkDefaultFont", 11, "bold"),
    )
    style.configure(
        "Statut.TLabel", background=CARTE, foreground=ENCRE,
        font=("TkDefaultFont", 10),
    )
    style.configure(
        "Analyse.TLabel", background=CARTE, foreground=ENCRE,
        font=("TkDefaultFont", 10),
    )
    style.configure(
        "Card.TLabelframe", background=CARTE, bordercolor="#d8e1ec",
        labelbackground=CARTE, foreground=ACCENT,
    )
    style.configure(
        "Card.TLabelframe.Label", background=CARTE, foreground=ACCENT,
        font=("TkDefaultFont", 10, "bold"),
    )
    style.configure(
        "Outil.TButton", background="#f2f6fa", foreground="#233b55",
        bordercolor="#cddaea", padding=(10, 7), font=("TkDefaultFont", 10),
    )
    style.map(
        "Outil.TButton",
        background=[("active", ACCENT_CLAIR), ("pressed", "#c9dff3")],
    )
    style.configure("Card.TPanedwindow", background=FOND)
    style.configure(
        "TCombobox", fieldbackground="#ffffff", background="#f2f6fa",
        arrowcolor=ACCENT, padding=3,
    )
    style.configure("TScale", background=CARTE, troughcolor="#dbe6f2")


class ZoneCanvas(ttk.Frame):
    """Carte contenant un titre, un Canvas et la légende des brins."""

    def __init__(
        self, parent, titre: str, sous_titre: str = "", hauteur: int = 400
    ) -> None:
        super().__init__(parent, style="Card.TFrame", padding=(12, 10))

        entete = ttk.Frame(self, style="Card.TFrame")
        entete.pack(fill="x", pady=(0, 8))
        pastille = tk.Canvas(
            entete, width=12, height=12, bg=CARTE, highlightthickness=0
        )
        pastille.create_oval(1, 1, 11, 11, fill=ACCENT, outline="")
        pastille.pack(side="left", padx=(0, 7))
        ttk.Label(entete, text=titre, style="Titre.TLabel").pack(side="left")
        if sous_titre:
            ttk.Label(entete, text=sous_titre, style="Mut.TLabel").pack(
                side="left", padx=(10, 0)
            )

        cadre = ttk.Frame(self, style="Card.TFrame")
        cadre.pack(fill="both", expand=True)
        self.canvas = tk.Canvas(
            cadre, bg="#ffffff", highlightthickness=0, height=hauteur
        )
        scrollbar_y = ttk.Scrollbar(cadre, orient="vertical", command=self.canvas.yview)
        scrollbar_x = ttk.Scrollbar(
            cadre, orient="horizontal", command=self.canvas.xview
        )
        self.canvas.configure(
            yscrollcommand=scrollbar_y.set, xscrollcommand=scrollbar_x.set
        )
        self.canvas.grid(row=0, column=0, sticky="nsew")
        scrollbar_y.grid(row=0, column=1, sticky="ns")
        scrollbar_x.grid(row=1, column=0, sticky="ew")
        cadre.rowconfigure(0, weight=1)
        cadre.columnconfigure(0, weight=1)

        self.legende = ttk.Frame(self, style="Card.TFrame")
        self.legende.pack(fill="x", pady=(8, 0))

    def fond(self, largeur: float, hauteur: float, brins: int, nb_lignes: int) -> None:
        """Guides discrets : bandeau supérieur, lignes et colonnes."""
        canvas = self.canvas
        canvas.create_rectangle(
            0, 0, largeur, rendu.HAUT, fill="#f8fafc", outline=""
        )
        for rang in range(nb_lignes + 1):
            y = rendu.HAUT + rang * rendu.PAS
            canvas.create_line(0, y, largeur, y, fill="#eef2f7")
        for j in range(1, brins):
            x = (
                rendu.x_emplacement(j - 1, brins, largeur)
                + rendu.x_emplacement(j, brins, largeur)
            ) / 2
            canvas.create_line(x, 0, x, hauteur, fill="#f2f5f9", dash=(2, 6))

    def mettre_legende(self, couleurs, nombre: int) -> None:
        """Pastilles numérotées rappelant la couleur de chaque brin."""
        for widget in self.legende.winfo_children():
            widget.destroy()
        for identifiant in range(nombre):
            couleur = couleurs[identifiant]
            tk.Label(
                self.legende,
                text=str(identifiant),
                bg=couleur,
                fg=_contraste(couleur),
                font=("TkDefaultFont", 8, "bold"),
                width=2,
                relief="flat",
            ).pack(side="left", padx=(0, 3))


class Application(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        _appliquer_style()
        self.configure(bg=FOND)
        self.title("Tresse — éditeur de motifs")
        self.geometry("1200x760")
        self.minsize(920, 640)

        self.modele = Modele()
        self.passe_dessus = tk.BooleanVar(value=True)
        self._curseur: tuple[float, float] | None = None
        self._glissement: int | None = None
        self._selection: int | None = None
        self._shift = False
        self._legende_brins: int | None = None
        self.pastilles: list[tuple[float, float, float, int, int]] = []

        # Historique des modifications du motif (annuler / rétablir).
        self._historique: list[tuple[int, tuple[Croisement, ...]]] = []
        self._futur: list[tuple[int, tuple[Croisement, ...]]] = []

        self._construire_interface()
        self.redessiner()

    # ------------------------------------------------------------- interface
    def _construire_interface(self) -> None:
        # ---------------- deux onglets : éditeur et générateur
        self.cahier = ttk.Notebook(self)
        self.cahier.pack(fill="both", expand=True)
        editeur = ttk.Frame(self.cahier)
        generateur = ttk.Frame(self.cahier)
        self.cahier.add(editeur, text="  Éditeur  ")
        self.cahier.add(generateur, text="  Générateur  ")

        # ---------------- en-tête
        entete = tk.Frame(editeur, bg=NAVY, height=76)
        entete.pack(fill="x")
        entete.pack_propagate(False)
        logo = tk.Canvas(entete, width=54, height=54, bg=NAVY, highlightthickness=0)
        logo.create_line(8, 6, 30, 48, fill="#e41a1c", width=6, capstyle="round")
        logo.create_line(28, 6, 8, 48, fill="#377eb8", width=6, capstyle="round")
        logo.create_line(18, 6, 18, 48, fill="#4daf4a", width=4, capstyle="round")
        logo.pack(side="left", padx=(18, 12), pady=10)
        titres = tk.Frame(entete, bg=NAVY)
        titres.pack(side="left", pady=12)
        tk.Label(
            titres, text="Tresse", bg=NAVY, fg="#ffffff",
            font=("TkDefaultFont", 18, "bold"),
        ).pack(anchor="w")
        tk.Label(
            titres, text="Éditeur de motifs de tresse", bg=NAVY, fg="#a9c4e0",
            font=("TkDefaultFont", 10),
        ).pack(anchor="w")
        tk.Label(
            entete, text="Glissez  ·  Répétez  ·  Exportez", bg=NAVY,
            fg="#8aa8c8", font=("TkDefaultFont", 9),
        ).pack(side="right", padx=20)

        # ---------------- barre de réglages
        barre = ttk.Frame(editeur, style="Card.TFrame", padding=(14, 10))
        barre.pack(fill="x", padx=10, pady=(10, 6))
        ttk.Label(barre, text="Brins", style="Etiquette.TLabel").pack(side="left")
        self.combo_brins = ttk.Combobox(
            barre,
            values=[str(n) for n in range(N_MIN, N_MAX + 1)],
            state="readonly",
            width=5,
        )
        self.combo_brins.set(str(self.modele.brins))
        self.combo_brins.pack(side="left", padx=(8, 22))
        self.combo_brins.bind("<<ComboboxSelected>>", self._changer_brins)

        ttk.Label(barre, text="Répétitions", style="Etiquette.TLabel").pack(side="left")
        self.repetitions_var = tk.IntVar(value=self.modele.repetitions)
        echelle = ttk.Scale(
            barre,
            from_=REP_MIN,
            to=REP_MAX,
            orient="horizontal",
            variable=self.repetitions_var,
            command=self._changer_repetitions,
            length=150,
        )
        echelle.pack(side="left", padx=8)
        self.repetitions_label = ttk.Label(
            barre, text=str(self.modele.repetitions), style="Valeur.TLabel", width=3
        )
        self.repetitions_label.pack(side="left")

        ttk.Checkbutton(
            barre,
            text="brin déplacé passe dessus   (Maj pour inverser)",
            variable=self.passe_dessus,
            command=self.redessiner,
        ).pack(side="left", padx=(28, 0))

        # ---------------- panneaux de dessin
        panneaux = ttk.PanedWindow(
            editeur, orient="horizontal", style="Card.TPanedwindow"
        )
        panneaux.pack(fill="both", expand=True, padx=10, pady=6)
        self.zone_gauche = ZoneCanvas(
            panneaux, "Motif", "glissez un brin sur un autre"
        )
        self.zone_droite = ZoneCanvas(
            panneaux, "Tresse", "motif répété"
        )
        panneaux.add(self.zone_gauche, weight=1)
        panneaux.add(self.zone_droite, weight=1)

        self.zone_gauche.canvas.bind("<ButtonPress-1>", self._debut_glisser)
        self.zone_gauche.canvas.bind("<B1-Motion>", self._pendant_glisser)
        self.zone_gauche.canvas.bind("<ButtonRelease-1>", self._fin_glisser)

        # ---------------- barre d'actions
        bas = ttk.Frame(editeur, style="Card.TFrame", padding=(10, 8))
        bas.pack(fill="x", padx=10, pady=(0, 6))
        actions = (
            ("↶  Annuler", self.annuler),
            ("↷  Rétablir", self.retablir),
            ("⟲  Réinitialiser", self.reinitialiser),
            ("▣  Sauvegarder…", self.sauvegarder),
            ("▤  Charger…", self.charger),
            ("◈  Exporter PNG…", self.exporter_png),
            ("◇  Exporter SVG…", self.exporter_svg),
        )
        for index, (texte, commande) in enumerate(actions):
            if index in (3, 5):
                ttk.Separator(bas, orient="vertical").pack(
                    side="left", fill="y", padx=8
                )
            ttk.Button(
                bas, text=texte, command=commande, style="Outil.TButton"
            ).pack(side="left", padx=(0, 6))

        # ---------------- statut et analyse
        carte_statut = ttk.Frame(editeur, style="Card.TFrame", padding=(12, 9))
        carte_statut.pack(fill="x", padx=10, pady=(0, 6))
        self.statut_point = tk.Label(
            carte_statut, text="●", bg=CARTE, fg=ACCENT,
            font=("TkDefaultFont", 12),
        )
        self.statut_point.pack(side="left", padx=(0, 9))
        self.statut = ttk.Label(carte_statut, style="Statut.TLabel", anchor="w")
        self.statut.pack(side="left", fill="x")

        analyse = ttk.LabelFrame(
            editeur, text=" Analyse ", style="Card.TLabelframe", padding=(12, 8)
        )
        analyse.pack(fill="x", padx=10, pady=(0, 4))
        self.analyse_tressage = ttk.Label(analyse, style="Analyse.TLabel", anchor="w")
        self.analyse_tressage.pack(fill="x")
        self.analyse_composantes = ttk.Label(
            analyse, style="Analyse.TLabel", anchor="w"
        )
        self.analyse_composantes.pack(fill="x")

        ttk.Label(
            editeur,
            text="Raccourcis : Ctrl+Z / Ctrl+Y  ·  Ctrl+S / Ctrl+O  ·  Suppr  "
            "·  ←/→ croiser  ·  Maj inverser",
            style="Pied.TLabel",
        ).pack(fill="x", padx=12, pady=(0, 8))

        # Raccourcis clavier.
        self.bind_all("<Control-z>", lambda _e: self.annuler())
        self.bind_all("<Control-y>", lambda _e: self.retablir())
        self.bind_all("<Control-Shift-Z>", lambda _e: self.retablir())
        self.bind_all("<Control-s>", lambda _e: self.sauvegarder())
        self.bind_all("<Control-o>", lambda _e: self.charger())
        self.bind_all("<Delete>", lambda _e: self.reinitialiser())
        self.bind_all("<Left>", lambda evenement: self._croiser_clavier(-1, evenement))
        self.bind_all("<Right>", lambda evenement: self._croiser_clavier(1, evenement))
        for touche in ("<Shift_L>", "<Shift_R>"):
            self.bind_all(touche, self._shift_presse)
            self.bind_all("<KeyRelease-" + touche[1:-1] + ">", self._shift_relache)

        self._construire_generateur(generateur)

    # ------------------------------------------------------- onglet générateur
    def _construire_generateur(self, parent: ttk.Frame) -> None:
        """Champs de paramètres et suivi de la génération par lots."""
        import generateur as module_generateur

        self._generateur_module = module_generateur
        self._gen_thread = None
        self._gen_queue = None
        self._gen_recu = 0

        entete = tk.Frame(parent, bg=NAVY, height=76)
        entete.pack(fill="x")
        entete.pack_propagate(False)
        tk.Label(
            entete, text="Générateur de collection", bg=NAVY, fg="#ffffff",
            font=("TkDefaultFont", 18, "bold"),
        ).pack(anchor="w", padx=20, pady=14)
        tk.Label(
            entete,
            text="Toutes les tresses à un seul composant, sans brin isolé",
            bg=NAVY, fg="#a9c4e0", font=("TkDefaultFont", 10),
        ).pack(anchor="w", padx=20)

        carte = ttk.Frame(parent, style="Card.TFrame", padding=(18, 16))
        carte.pack(fill="x", padx=10, pady=(10, 6))

        lignes = ttk.Frame(carte)
        lignes.pack(fill="x")
        for titre in ("Brins (n)", "Étapes (q)", "Répétitions"):
            ttk.Label(lignes, text=titre, style="Etiquette.TLabel").pack(
                side="left", padx=(0, 8)
            )

        self.gen_brins = tk.IntVar(value=self.modele.brins)
        self.gen_etapes = tk.IntVar(value=max(3, self.modele.brins - 1))
        self.gen_repetitions = tk.IntVar(value=self.modele.repetitions)
        for variable, minimum, maximum in (
            (self.gen_brins, N_MIN, N_MAX),
            (self.gen_etapes, 1, 12),
            (self.gen_repetitions, REP_MIN, REP_MAX),
        ):
            ttk.Spinbox(
                lignes, from_=minimum, to=maximum, width=6,
                textvariable=variable, format="%d",
            ).pack(side="left", padx=(0, 22))

        ttk.Label(carte, text="Dossier de sortie", style="Etiquette.TLabel").pack(
            anchor="w", pady=(14, 4)
        )
        chemin = ttk.Frame(carte)
        chemin.pack(fill="x")
        self.gen_dossier = tk.StringVar(value="tresses_generees")
        ttk.Entry(chemin, textvariable=self.gen_dossier).pack(
            side="left", fill="x", expand=True, padx=(0, 8)
        )
        ttk.Button(
            chemin, text="Parcourir…", command=self._choisir_dossier,
            style="Outil.TButton",
        ).pack(side="left")

        ttk.Label(
            carte,
            text="Les tresses sont rangées par famille de croisements. Sont "
            "écartés les motifs où deux croisements s'annulent (même entre "
            "répétitions), les motifs identiques à rotation, miroir ou lecture "
            "à l'envers près, ainsi que les images identiques ; seuls des "
            "fichiers PNG sont créés.",
            style="Mut.TLabel", wraplength=620, justify="left",
        ).pack(anchor="w", pady=(12, 10))

        self.gen_bouton = ttk.Button(
            carte, text="⚙  Générer les images", command=self._lancer_generation,
            style="Outil.TButton",
        )
        self.gen_bouton.pack(anchor="w")

        suivi = ttk.LabelFrame(
            parent, text=" Suivi ", style="Card.TLabelframe", padding=(14, 12)
        )
        suivi.pack(fill="x", padx=10, pady=(0, 6))
        self.gen_barre = ttk.Progressbar(suivi, mode="determinate", maximum=100)
        self.gen_barre.pack(fill="x")
        self.gen_etat = ttk.Label(
            suivi, text="Prêt.", style="Statut.TLabel", anchor="w"
        )
        self.gen_etat.pack(fill="x", pady=(8, 0))
        self.gen_resultat = ttk.Label(
            suivi, text="", style="Analyse.TLabel", anchor="w", wraplength=700
        )
        self.gen_resultat.pack(fill="x", pady=(4, 0))

        ttk.Label(
            parent,
            text="Astuce : avec n brins, il faut au moins n−1 étapes et "
            "une parité identique à n−1 pour obtenir une tresse fermée.",
            style="Pied.TLabel", wraplength=700, justify="left",
        ).pack(anchor="w", padx=12, pady=(0, 8))

    def _choisir_dossier(self) -> None:
        dossier = filedialog.askdirectory(title="Dossier de destination")
        if dossier:
            self.gen_dossier.set(dossier)

    def _lancer_generation(self) -> None:
        if self._gen_thread is not None and self._gen_thread.is_alive():
            return
        import queue
        import threading

        try:
            parametres = (
                self.gen_brins.get(),
                self.gen_etapes.get(),
                self.gen_repetitions.get(),
                self.gen_dossier.get().strip(),
            )
            self._generateur_module.valider_parametres(*parametres[:3])
            if not parametres[3]:
                raise self._generateur_module.ErreurGenerateur(
                    "Indiquez un dossier de sortie."
                )
            estimation = self._generateur_module.estimation(
                parametres[0], parametres[1]
            )
            limite = self._generateur_module.LIMITE_DEFAUT
            if estimation > limite:
                raise self._generateur_module.ErreurGenerateur(
                    f"Combinaisons estimées : {estimation:,} (limite {limite:,}). "
                    "Diminuez le nombre de brins ou d'étapes."
                )
            self._gen_estimation = estimation
        except (ValueError, self._generateur_module.ErreurGenerateur) as erreur:
            self.gen_resultat.configure(text=f"⚠ {erreur}", foreground=ALERTE)
            return

        self._gen_queue = queue.Queue()
        self.gen_barre.configure(value=0)
        self.gen_resultat.configure(text="", foreground=ENCRE)
        self.gen_etat.configure(text="Génération en cours…")
        self.gen_bouton.configure(state="disabled")

        def travailler() -> None:
            file = self._gen_queue

            def progression(candidats: int, ecrits: int) -> None:
                file.put(("progression", candidats, ecrits))

            try:
                statistiques = self._generateur_module.generer_collection(
                    *parametres, progression=progression
                )
                file.put(("fin", statistiques))
            except Exception as erreur:  # signalé dans le fil principal
                file.put(("erreur", str(erreur)))

        self._gen_thread = threading.Thread(target=travailler, daemon=True)
        self._gen_thread.start()
        self._gen_recu = 0
        self.after(100, self._surveiller_generation)

    def _surveiller_generation(self) -> None:
        if self._gen_queue is None:
            return
        while True:
            try:
                element = self._gen_queue.get_nowait()
            except Exception:
                break
            type_evenement = element[0]
            if type_evenement == "progression":
                _, candidats, ecrits = element
                self._gen_recu = candidats
                estimation = getattr(self, "_gen_estimation", 0)
                pourcent = min(100, int(100 * candidats / max(1, estimation)))
                self.gen_barre.configure(value=pourcent)
                self.gen_etat.configure(
                    text=f"{candidats:,} motifs examinés · {ecrits} image(s) écrite(s)"
                )
            elif type_evenement == "erreur":
                self._fin_generation(element[1], erreur=True)
                return
            elif type_evenement == "fin":
                stats = element[1]
                texte = (
                    f"Terminé : {stats.ecrits} PNG écrit(s) dans "
                    f"« {self.gen_dossier.get()} » · "
                    f"{stats.retenus} tresse(s) retenue(s) sur "
                    f"{stats.candidats} motif(s) examiné(s) · "
                    f"{stats.familles} famille(s) · "
                    f"{stats.equivalents} décalage(s)/miroir(s)/inverse(s) "
                    f"écarté(s) · {stats.annules} annulation(s) écartée(s) · "
                    f"{stats.doublons} doublon(s) supprimé(s)."
                )
                if stats.ecrits == 0 and not stats.candidats:
                    texte = (
                        "Aucune tresse possible avec ces paramètres : il faut "
                        "q ≥ n−1 et q de même parité que n−1."
                    )
                self._fin_generation(texte)
                return
        if self._gen_thread is not None and self._gen_thread.is_alive():
            self.after(100, self._surveiller_generation)

    def _fin_generation(self, texte: str, erreur: bool = False) -> None:
        self.gen_bouton.configure(state="normal")
        self.gen_barre.configure(value=100 if not erreur else 0)
        self.gen_etat.configure(text="Terminé." if not erreur else "Erreur.")
        self.gen_resultat.configure(text=texte, foreground=ALERTE if erreur else OK)
        self._gen_thread = None

    def _message(self, texte: str, ton: str = "info") -> None:
        """Met à jour le statut et la couleur de son indicateur."""
        self.statut.configure(text=texte)
        couleurs = {"info": ACCENT, "ok": OK, "alerte": ALERTE}
        self.statut_point.configure(fg=couleurs.get(ton, ACCENT))

    # -------------------------------------------------------------- dessiner
    def redessiner(self) -> None:
        brins = self.modele.brins
        motif = self.modele.motif
        isoles = self.modele.brins_non_tresses()

        if self._legende_brins != brins:
            self.zone_gauche.mettre_legende(COULEURS, brins)
            self.zone_droite.mettre_legende(COULEURS, brins)
            self._legende_brins = brins

        # Aperçu : motif simulé avec la même simplification que le modèle.
        motif_affiche = [Croisement(c.position, c.dessus) for c in motif]
        cible_apercu = None
        if self._glissement is not None and self._curseur is not None:
            cible = self._cible_sous_curseur(*self._curseur, large=True)
            if cible is not None and cible != self._glissement:
                cible_apercu = cible
                passe_dessus = self.passe_dessus.get() != self._shift
                for position, dessus in self._chemin(
                    self._glissement, cible, passe_dessus
                ):
                    if (
                        motif_affiche
                        and motif_affiche[-1].position == position
                        and motif_affiche[-1].dessus != dessus
                    ):
                        motif_affiche.pop()
                    else:
                        motif_affiche.append(Croisement(position, dessus))

        positions_affichees = list(range(brins))
        for croisement in motif_affiche:
            i = croisement.position
            positions_affichees[i], positions_affichees[i + 1] = (
                positions_affichees[i + 1],
                positions_affichees[i],
            )

        nb_lignes = len(motif_affiche)

        # ---------------- panneau gauche : motif en cours + pastilles
        canvas = self.zone_gauche.canvas
        canvas.delete("all")
        largeur, hauteur = rendu.dimensions(brins, nb_lignes, base=46)
        self.zone_gauche.fond(largeur, hauteur, brins, nb_lignes)
        backend = rendu.CanvasBackend(canvas)
        if motif_affiche:
            rendu.dessiner(backend, brins, motif_affiche, largeur, COULEURS)
        self.pastilles = rendu.dessiner_pastilles(
            backend,
            brins,
            largeur,
            nb_lignes,
            positions_affichees,
            COULEURS,
            isoles=isoles,
            selection=self._selection,
            cible=cible_apercu,
        )
        if self._curseur is not None and cible_apercu is None:
            backend.cercle(self._curseur[0], self._curseur[1], 17, "#444444", 2)
        canvas.configure(scrollregion=(0, 0, largeur, hauteur))

        # ---------------- panneau droit : motif répété
        canvas2 = self.zone_droite.canvas
        canvas2.delete("all")
        etats = self.modele.etats_repetes()
        largeur2, hauteur2 = rendu.dimensions(brins, len(etats))
        self.zone_droite.fond(largeur2, hauteur2, brins, len(etats))
        if etats:
            rendu.dessiner(
                rendu.CanvasBackend(canvas2), brins, etats, largeur2, COULEURS
            )
        canvas2.configure(scrollregion=(0, 0, largeur2, hauteur2))

        # ---------------- ligne de statut
        permutation = self.modele.permutation_finale()
        message = (
            f"{len(motif)} croisement(s) — permutation après un motif : {permutation}"
        )
        if motif and self.modele.est_ferme():
            message += "  (motif fermé)"
        self._message(message)

        # ---------------- analyse des brins
        if not motif:
            self.analyse_tressage.configure(
                text="En attente d'un croisement…", foreground="#555555"
            )
            self.analyse_composantes.configure(text="", foreground="#555555")
        else:
            if isoles:
                self.analyse_tressage.configure(
                    text="⚠ Brins non attachés à la tresse (aucun croisement) : "
                    + self._liste(isoles),
                    foreground="#b35800",
                )
            else:
                self.analyse_tressage.configure(
                    text="✓ Tous les brins participent au motif.",
                    foreground="#1b7a3d",
                )
            composants = self.modele.composants_fermes()
            detaches = self.modele.brins_detaches()
            if detaches:
                self.analyse_composantes.configure(
                    text=f"⚠ À la fermeture : {len(composants)} composantes séparées "
                    "— boucle isolée pour le(s) brin(s) "
                    + self._liste(detaches),
                    foreground="#b35800",
                )
            else:
                self.analyse_composantes.configure(
                    text=f"✓ À la fermeture : {len(composants)} composante(s) — "
                    "aucune boucle réduite à un seul brin.",
                    foreground="#1b7a3d",
                )

    @staticmethod
    def _liste(identifiants) -> str:
        return ", ".join(str(i) for i in identifiants)

    # ------------------------------------------------------------- glisser
    def _coordonnees_canvas(self, event):
        canvas = self.zone_gauche.canvas
        return canvas.canvasx(event.x), canvas.canvasy(event.y)

    def _cible_sous_curseur(
        self, x: float, y: float, large: bool = False
    ) -> int | None:
        """Pastille visée.

        Pendant un glisser, les pastilles descendent d'autant de lignes qu'il
        y a de croisements aperçus ; la tolérance verticale est alors élargie.
        """
        if not self.pastilles:
            return None
        meilleure = min(self.pastilles, key=lambda p: abs(p[0] - x))
        tolerance_y = 260 if large else 62
        if (
            abs(meilleure[0] - x) <= meilleure[2] + 14
            and abs(meilleure[1] - y) <= tolerance_y
        ):
            return meilleure[3]
        return None

    def _debut_glisser(self, event) -> None:
        x, y = self._coordonnees_canvas(event)
        emplacement = self._cible_sous_curseur(x, y)
        if emplacement is None:
            return
        self._selection = emplacement
        self._glissement = emplacement
        self._shift = bool(getattr(event, "state", 0) & 0x0001) or self._shift
        self._curseur = (x, y)
        self.redessiner()

    def _pendant_glisser(self, event) -> None:
        if self._glissement is None:
            return
        self._shift = bool(getattr(event, "state", 0) & 0x0001) or self._shift
        self._curseur = self._coordonnees_canvas(event)
        self.redessiner()

    def _fin_glisser(self, event) -> None:
        if self._glissement is None:
            return
        source = self._glissement
        shift = bool(getattr(event, "state", 0) & 0x0001) or self._shift
        x, y = self._coordonnees_canvas(event)
        cible = self._cible_sous_curseur(x, y, large=True)
        self._glissement = None
        self._curseur = None
        self._shift = False

        if cible is None or cible == source:
            self.redessiner()
            self._message(
                "Déplacement ignoré : relâchez sur une pastille.", "alerte"
            )
            return

        self._enregistrer()
        self.modele.deplacer(source, cible, self.passe_dessus.get() != shift)
        annulations = self.modele.annulations_recentes
        self._selection = cible
        self.redessiner()
        if annulations:
            self._message(
                f"{annulations} croisement(s) annulé(s) : le brin revient "
                "à sa position, le trajet reste droit.",
                "alerte",
            )

    def _croiser_clavier(self, direction: int, evenement) -> None:
        """Flèche gauche/droite : croise le brin sélectionné avec son voisin."""
        if isinstance(self.focus_get(), (ttk.Combobox, ttk.Scale)):
            return
        if self._selection is None:
            self._message(
                "Cliquez d'abord sur un brin pour le sélectionner.", "alerte"
            )
            return
        cible = self._selection + direction
        if not 0 <= cible < self.modele.brins:
            return
        self._enregistrer()
        shift = bool(getattr(evenement, "state", 0) & 0x0001)
        self.modele.deplacer(
            self._selection, cible, self.passe_dessus.get() != shift
        )
        annulations = self.modele.annulations_recentes
        self._selection = cible
        self.redessiner()
        if annulations:
            self._message(
                f"{annulations} croisement(s) annulé(s) : le brin revient "
                "à sa position, le trajet reste droit.",
                "alerte",
            )

    # ------------------------------------------------------ Maj et aperçus
    def _shift_presse(self, evenement=None) -> None:
        self._shift = True
        if self._glissement is not None:
            self.redessiner()

    def _shift_relache(self, evenement=None) -> None:
        self._shift = False
        if self._glissement is not None:
            self.redessiner()

    @staticmethod
    def _chemin(source: int, cible: int, passe_dessus: bool):
        """Suite des croisements générés en allant de `source` à `cible`."""
        if source == cible:
            return []
        pas = 1 if cible > source else -1
        courant = source
        chemin = []
        while courant != cible:
            suivant = courant + pas
            gauche = min(courant, suivant)
            dessus = (courant == gauche) if passe_dessus else (courant != gauche)
            chemin.append((gauche, dessus))
            courant = suivant
        return chemin

    # ------------------------------------------------------------ historique
    def _instantane(self) -> tuple[int, tuple[Croisement, ...]]:
        return (self.modele.brins, tuple(self.modele.motif))

    def _enregistrer(self) -> None:
        self._historique.append(self._instantane())
        if len(self._historique) > HISTORIQUE_MAX:
            self._historique.pop(0)
        self._futur.clear()

    def _restaurer(self, instantane) -> None:
        brins, croisements = instantane
        self.modele.changer_brins(brins)
        self.modele.appliquer_motif(croisements)
        self.combo_brins.set(str(brins))

    def annuler(self) -> None:
        if not self._historique:
            self._message("Rien à annuler.", "alerte")
            return
        self._futur.append(self._instantane())
        self._restaurer(self._historique.pop())
        self.redessiner()

    def retablir(self) -> None:
        if not self._futur:
            self._message("Rien à rétablir.", "alerte")
            return
        self._historique.append(self._instantane())
        self._restaurer(self._futur.pop())
        self.redessiner()

    # ------------------------------------------------------------- contrôles
    def _changer_brins(self, _event=None) -> None:
        nouveau = int(self.combo_brins.get())
        if nouveau == self.modele.brins:
            return
        if self.modele.motif and not messagebox.askyesno(
            "Changer le nombre de brins",
            "Cela efface le motif en cours. Continuer ?",
            parent=self,
        ):
            self.combo_brins.set(str(self.modele.brins))
            return
        self._enregistrer()
        self.modele.changer_brins(nouveau)
        self._selection = None
        self.redessiner()

    def _changer_repetitions(self, valeur) -> None:
        repetitions = int(round(float(valeur)))
        repetitions = max(REP_MIN, min(REP_MAX, repetitions))
        self.modele.repetitions = repetitions
        self.repetitions_label.configure(text=str(repetitions))
        self.redessiner()

    # -------------------------------------------------------------- actions
    def reinitialiser(self) -> None:
        if self.modele.motif:
            self._enregistrer()
        self.modele.reinitialiser()
        self._selection = None
        self.redessiner()

    def sauvegarder(self) -> None:
        chemin = filedialog.asksaveasfilename(
            title="Sauvegarder le motif",
            defaultextension=".json",
            filetypes=[("Fichiers JSON", "*.json"), ("Tous les fichiers", "*.*")],
        )
        if not chemin:
            return
        try:
            with open(chemin, "w", encoding="utf-8") as fichier:
                json.dump(self.modele.to_dict(), fichier, ensure_ascii=False, indent=2)
        except OSError as erreur:
            messagebox.showerror("Sauvegarde impossible", str(erreur), parent=self)
            return
        self._message(f"Motif sauvegardé : {chemin}", "ok")

    def charger(self) -> None:
        chemin = filedialog.askopenfilename(
            title="Charger un motif",
            filetypes=[("Fichiers JSON", "*.json"), ("Tous les fichiers", "*.*")],
        )
        if not chemin:
            return
        try:
            with open(chemin, "r", encoding="utf-8") as fichier:
                donnees = json.load(fichier)
            modele = Modele.from_dict(donnees)
        except (OSError, json.JSONDecodeError, ErreurMotif) as erreur:
            messagebox.showerror("Chargement impossible", str(erreur), parent=self)
            return
        self._enregistrer()
        self.modele = modele
        self._selection = None
        self.combo_brins.set(str(modele.brins))
        self.repetitions_var.set(modele.repetitions)
        self.repetitions_label.configure(text=str(modele.repetitions))
        self.redessiner()
        self._message(f"Motif chargé : {chemin}", "ok")

    def _demander_fichier(self, titre: str, extension: str, type_description: str):
        return filedialog.asksaveasfilename(
            title=titre,
            defaultextension=extension,
            filetypes=[(type_description, f"*{extension}"), ("Tous les fichiers", "*.*")],
        )

    def exporter_png(self) -> None:
        if not self.modele.motif:
            messagebox.showinfo(
                "Export PNG", "Ajoutez d'abord un croisement dans le motif.", parent=self
            )
            return
        chemin = self._demander_fichier(
            "Exporter la tresse en PNG", ".png", "Images PNG"
        )
        if not chemin:
            return
        try:
            rendu.exporter_png(self.modele, chemin, COULEURS)
        except OSError as erreur:
            messagebox.showerror("Export impossible", str(erreur), parent=self)
            return
        self._message(f"Image PNG exportée : {chemin}", "ok")

    def exporter_svg(self) -> None:
        if not self.modele.motif:
            messagebox.showinfo(
                "Export SVG", "Ajoutez d'abord un croisement dans le motif.", parent=self
            )
            return
        chemin = self._demander_fichier(
            "Exporter la tresse en SVG", ".svg", "Fichiers SVG"
        )
        if not chemin:
            return
        try:
            rendu.exporter_svg(self.modele, chemin, COULEURS)
        except OSError as erreur:
            messagebox.showerror("Export impossible", str(erreur), parent=self)
            return
        self._message(f"Image SVG exportée : {chemin}", "ok")


def main() -> None:
    Application().mainloop()


if __name__ == "__main__":
    main()

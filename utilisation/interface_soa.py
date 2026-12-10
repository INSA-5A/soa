import json
import re
import sys
import tkinter as tk
from dataclasses import dataclass
from queue import Empty, Queue
from threading import Thread
from tkinter import ttk
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from uuid import UUID, uuid4


@dataclass(frozen=True)
class Champ:
    cle: str
    libelle: str
    type: str = "texte"
    facultatif: bool = False

    def lire(self, saisie):
        saisie = saisie.strip()
        if not saisie:
            if self.facultatif:
                return None
            raise ValueError(f"Renseignez le champ « {self.libelle} ».")
        if self.type == "texte":
            return saisie
        if self.type == "uuid":
            try:
                return str(UUID(saisie))
            except ValueError:
                raise ValueError(f"« {self.libelle} » doit être un UUID valide.") from None

        minimum = 1 if self.type == "positif" else 0
        maximum = 2**31 - 1 if self.type == "int" else 2**63 - 1
        try:
            valeur = int(saisie)
        except ValueError:
            raise ValueError(f"« {self.libelle} » doit être un entier.") from None
        if not minimum <= valeur <= maximum:
            raise ValueError(f"« {self.libelle} » doit être compris entre {minimum} et {maximum}.")
        return valeur


@dataclass(frozen=True)
class Action:
    libelle: str
    methode: str
    chemin: str
    champs: tuple[Champ, ...] = ()
    corps: tuple[str, ...] | str | None = None
    parametres: tuple[str, ...] = ()
    lignes_commande: bool = False

    def preparer(self, port, valeurs):
        url = f"http://localhost:{port}{self.chemin.format_map(valeurs)}"
        if self.parametres:
            url += "?" + urlencode({cle: valeurs[cle] for cle in self.parametres})
        corps = None
        if isinstance(self.corps, str):
            corps = valeurs[self.corps]
        elif self.corps is not None:
            corps = {cle: valeurs[cle] for cle in self.corps if valeurs.get(cle) is not None}
        return url, corps


ARTICLE = Champ("id", "Identifiant de l’article", "long")
CLIENT = Champ("id", "Identifiant du client", "long")
COMMANDE = Champ("id", "Identifiant de la commande", "long")
PRODUIT = Champ("productID", "Identifiant de l’article", "long")
QUANTITE_COMMANDEE = Champ("desiredNumber", "Quantité demandée", "int")
COORDONNEES = (Champ("name", "Nom"), Champ("address", "Adresse"), Champ("mail", "E-mail"))
CHAMPS_COMMANDE = (Champ("clientID", "Identifiant du client", "long"),)
CORPS_COMMANDE = ("clientID", "orderedProducts")

SERVICES = {
    "Articles": (8083, (
        Action("Ajouter", "POST", "/article",
               (Champ("nom", "Nom"), Champ("stock", "Stock initial", "long", facultatif=True)),
               ("nom", "stock")),
        Action("Consulter", "GET", "/article/{id}", (ARTICLE,)),
        Action("Modifier", "PUT", "/article/{id}",
               (ARTICLE, Champ("nom", "Nouveau nom", facultatif=True),
                Champ("stock", "Nouveau stock", "long", facultatif=True)), ("nom", "stock")),
        Action("Supprimer", "DELETE", "/article/{id}", (ARTICLE,)),
        Action("Vérifier le stock", "GET", "/article/{id}/stock",
               (ARTICLE, Champ("quantite", "Quantité à vérifier", "long")), parametres=("quantite",)),
        Action("Restituer du stock", "PUT", "/article/{id}/stock/returns/{returnId}",
               (ARTICLE, Champ("returnId", "Identifiant du retour", "uuid"),
                Champ("quantity", "Quantité à restituer", "positif")), "quantity"),
    )),
    "Clients": (8081, (
        Action("Ajouter", "POST", "/client", COORDONNEES, ("name", "address", "mail")),
        Action("Consulter", "GET", "/client/{id}", (CLIENT,)),
        Action("Modifier", "PUT", "/client/{id}", (CLIENT, *COORDONNEES), ("name", "address", "mail")),
        Action("Supprimer", "DELETE", "/client/{id}", (CLIENT,)),
        Action("Vérifier l’existence", "GET", "/client/exists/{id}", (CLIENT,)),
    )),
    "Commandes": (8082, (
        Action("Créer", "POST", "/order", CHAMPS_COMMANDE, CORPS_COMMANDE, lignes_commande=True),
        Action("Consulter", "GET", "/order/{id}", (COMMANDE,)),
        Action("Modifier", "PUT", "/order/{id}", (COMMANDE, *CHAMPS_COMMANDE),
               CORPS_COMMANDE, lignes_commande=True),
        Action("Supprimer", "DELETE", "/order/{id}", (COMMANDE,)),
        Action("Lister les commandes en attente", "GET", "/order"),
        Action("Mettre à jour la quantité satisfaite", "PUT", "/order/{id}/{productID}/{value}",
               (COMMANDE, PRODUIT, Champ("value", "Quantité satisfaite", "int"))),
    )),
}

FOND = "#f4f3ef"
SURFACE = "#ffffff"
BORDURE = "#d5d4ce"
TEXTE = "#272821"
SECONDAIRE = "#555950"
ACCENT = "#b43e24"
ACCENT_CLAIR = "#fbeae2"
CONSOLE = "#f8f8f5"
POLICE_CHAMP = ("Segoe UI", 13)
COULEURS_METHODES = {
    "GET": ("#244da9", "#e8efff"),
    "POST": ("#09634f", "#e1f5ed"),
    "PUT": ("#794814", "#fff1d8"),
    "DELETE": ("#9c2b43", "#fce8ee"),
}
JETONS_JSON = re.compile(
    r'(?P<cle>"(?:[^"\\]|\\.)*"(?=\s*:))|(?P<chaine>"(?:[^"\\]|\\.)*")'
    r'|(?P<nombre>(?<!\w)-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)(?!\w)'
    r'|(?P<litteral>\b(?:true|false|null)\b)'
)


def json_formate(objet):
    return json.dumps(objet, ensure_ascii=False, indent=2)


def envoyer(methode, url, corps, reponses):
    donnees = None if corps is None else json.dumps(corps, ensure_ascii=False).encode("utf-8")
    entetes = {"Accept": "application/json, text/plain, */*;q=0.1"}
    if donnees is not None:
        entetes["Content-Type"] = "application/json"
    requete = Request(url, data=donnees, headers=entetes, method=methode)
    try:
        try:
            flux = urlopen(requete, timeout=12)
        except HTTPError as erreur_http:
            flux = erreur_http
        with flux:
            reponse = flux.read().decode(flux.headers.get_content_charset() or "utf-8", errors="replace")
            reponses.put((flux.code, f"HTTP {flux.code} · {flux.reason}", reponse))
    except OSError as erreur:
        detail = erreur.reason if isinstance(erreur, URLError) else erreur
        reponses.put((None, "Connexion impossible",
                      f"Vérifiez que le service est démarré à cette adresse.\n\n{url}\n\n{detail}"))


class LignesCommande(ttk.Frame):
    def __init__(self, parent, signaler_erreur):
        super().__init__(parent, style="Lignes.TFrame", padding=(12, 9))
        self.signaler_erreur = signaler_erreur
        self.article = tk.StringVar()
        self.quantite = tk.StringVar()
        self.columnconfigure((0, 1), weight=1, uniform="champs")

        ttk.Label(self, text="Articles de la commande", style="Section.TLabel").grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 7))
        ttk.Label(self, text="Identifiant de l’article", style="Lignes.TLabel").grid(row=1, column=0, sticky="w")
        ttk.Label(self, text="Quantité demandée", style="Lignes.TLabel").grid(row=1, column=1, sticky="w", padx=(8, 0))
        self.saisie_article = ttk.Entry(self, textvariable=self.article, width=11, font=POLICE_CHAMP)
        self.saisie_article.grid(row=2, column=0, sticky="ew")
        saisie_quantite = ttk.Entry(self, textvariable=self.quantite, width=10, font=POLICE_CHAMP)
        saisie_quantite.grid(row=2, column=1, sticky="ew", padx=(8, 0))
        saisie_quantite.bind("<Return>", self.ajouter)

        self.table = ttk.Treeview(self, columns=("article", "quantite"), show="headings", height=2)
        self.table.heading("article", text="Article")
        self.table.heading("quantite", text="Quantité")
        self.table.column("article", width=90, minwidth=55)
        self.table.column("quantite", width=90, minwidth=65, anchor="e")
        self.table.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(9, 6))
        defiler = ttk.Scrollbar(self, orient="vertical", command=self.table.yview)
        defiler.grid(row=3, column=2, sticky="ns", pady=(9, 6))
        self.table.configure(yscrollcommand=defiler.set)
        ttk.Button(self, text="Retirer la sélection", command=self.retirer).grid(
            row=4, column=0, sticky="w")
        ttk.Button(self, text="Ajouter la ligne", style="Ajouter.TButton", command=self.ajouter).grid(
            row=4, column=1, sticky="e")

    def ligne_saisie(self):
        return (PRODUIT.lire(self.article.get()), QUANTITE_COMMANDEE.lire(self.quantite.get()))

    def ajouter(self, event=None):
        try:
            valeurs = self.ligne_saisie()
        except ValueError as erreur:
            self.signaler_erreur(str(erreur))
            return
        self.table.insert("", "end", values=valeurs)
        self.article.set("")
        self.quantite.set("")
        self.saisie_article.focus_set()

    def retirer(self):
        self.table.delete(*self.table.selection())

    def lire(self):
        lignes = [self.table.item(ligne, "values") for ligne in self.table.get_children()]
        if self.article.get().strip() or self.quantite.get().strip():
            lignes.append(self.ligne_saisie())
        return [{"productID": int(article), "desiredNumber": int(quantite)} for article, quantite in lignes]


class Formulaire(ttk.Frame):
    def __init__(self, parent, port, actions, signaler_erreur):
        super().__init__(parent, style="Panel.TFrame", padding=(0, 2, 0, 12))
        self.port = port
        self.actions = {action.libelle: action for action in actions}
        self.signaler_erreur = signaler_erreur
        self.columnconfigure(0, weight=1)

        self.rowconfigure(0, weight=1)
        self.vue = tk.Canvas(self, background=SURFACE, highlightthickness=0, width=1, height=1)
        self.vue.grid(row=0, column=0, sticky="nsew")
        defiler = ttk.Scrollbar(self, orient="vertical", command=self.vue.yview)
        defiler.grid(row=0, column=1, sticky="ns")
        contenu = ttk.Frame(self.vue, style="Panel.TFrame")
        contenu.columnconfigure(0, weight=1)
        bloc = self.vue.create_window(0, 0, window=contenu, anchor="nw")
        self.vue.bind("<Configure>", lambda e: self.vue.itemconfigure(bloc, width=e.width))
        contenu.bind("<Configure>", lambda e: self.vue.configure(scrollregion=self.vue.bbox(bloc)))

        def ajuster_barre(debut, fin):
            defiler.set(debut, fin)
            if float(debut) <= 0 and float(fin) >= 1:
                defiler.grid_remove()
            else:
                defiler.grid()

        self.vue.configure(yscrollcommand=ajuster_barre)
        operation = ttk.Frame(contenu, style="Panel.TFrame")
        operation.grid(row=0, column=0, sticky="ew", pady=(0, 16))
        operation.columnconfigure(0, weight=1)
        ttk.Label(operation, text="Action", style="Champ.TLabel").grid(row=0, column=0, sticky="w", pady=(0, 5))
        self.choix = ttk.Combobox(operation, values=list(self.actions), state="readonly", width=1, font=POLICE_CHAMP)
        self.choix.grid(row=1, column=0, sticky="ew")
        self.methode = ttk.Label(operation, width=7, anchor="center", padding=(6, 6))
        self.methode.grid(row=1, column=1, sticky="ns", padx=(8, 0))
        self.choix.current(0)
        self.choix.bind("<<ComboboxSelected>>", self.afficher_action)
        self.zone = ttk.Frame(contenu, style="Panel.TFrame")
        self.zone.columnconfigure(0, weight=1)
        self.zone.grid(row=1, column=0, sticky="nsew")
        self.afficher_action()

    @property
    def action(self):
        return self.actions[self.choix.get()]

    def afficher_action(self, event=None):
        self.vue.yview_moveto(0)
        methode = self.action.methode
        self.methode.configure(text=methode, style=f"{methode}.TLabel")
        for widget in self.zone.winfo_children():
            widget.destroy()
        self.saisies = {}
        self.lignes = None
        for ligne, champ in enumerate(self.action.champs):
            libelle = f"{champ.libelle} (facultatif)" if champ.facultatif else champ.libelle
            ttk.Label(self.zone, text=libelle, style="Champ.TLabel").grid(
                row=2 * ligne, column=0, columnspan=2, sticky="w", pady=(0, 4))
            valeur = tk.StringVar()
            self.saisies[champ.cle] = valeur
            entree = ttk.Entry(self.zone, textvariable=valeur, width=1, font=POLICE_CHAMP)
            entree.grid(row=2 * ligne + 1, column=0, columnspan=1 if champ.type == "uuid" else 2,
                        sticky="ew", pady=(0, 14))
            if champ.type == "uuid":
                valeur.set(str(uuid4()))
                ttk.Button(self.zone, text="Générer", command=lambda var=valeur: var.set(str(uuid4()))).grid(
                    row=2 * ligne + 1, column=1, padx=(8, 0), pady=(0, 14))
        if self.action.lignes_commande:
            self.lignes = LignesCommande(self.zone, self.signaler_erreur)
            self.lignes.grid(row=2 * len(self.action.champs), column=0, columnspan=2, sticky="ew")

    def lire(self):
        valeurs = {champ.cle: champ.lire(self.saisies[champ.cle].get()) for champ in self.action.champs}
        if self.lignes is not None:
            valeurs["orderedProducts"] = self.lignes.lire()
        return self.action.preparer(self.port, valeurs)


class Application:
    def __init__(self, fenetre):
        self.fenetre = fenetre
        self.reponses = Queue()
        fenetre.title("Requêtes SOA")
        echelle = fenetre.winfo_fpixels("1i") / 96
        largeur = min(round(1240 * echelle), fenetre.winfo_screenwidth() - round(32 * echelle))
        hauteur = min(round(800 * echelle), fenetre.winfo_screenheight() - round(96 * echelle))
        fenetre.geometry(f"{largeur}x{hauteur}")
        fenetre.minsize(min(largeur, round(880 * echelle)), min(hauteur, round(520 * echelle)))
        fenetre.configure(background=FOND)
        fenetre.columnconfigure(0, weight=1)
        fenetre.rowconfigure(1, weight=1)
        self.configurer_style()

        entete = ttk.Frame(fenetre, style="Entete.TFrame", padding=(24, 12))
        entete.grid(row=0, column=0, sticky="ew")
        ttk.Label(entete, text="›_", style="Marque.TLabel", padding=(9, 2)).pack(side="left", padx=(0, 12))
        ttk.Label(entete, text="Requêtes SOA", style="Titre.TLabel").pack(side="left")
        self.adresse = ttk.Label(entete, style="Adresse.TLabel", padding=(12, 7))
        self.adresse.pack(side="right")

        espace = ttk.Frame(fenetre, style="App.TFrame", padding=(24, 14, 24, 18))
        espace.grid(row=1, column=0, sticky="nsew")
        espace.columnconfigure(0, weight=1)
        espace.rowconfigure(1, weight=1)

        navigation = ttk.Frame(espace, style="App.TFrame")
        navigation.grid(row=0, column=0, sticky="ew", pady=(0, 14))
        navigation.columnconfigure((0, 1, 2), weight=1, uniform="navigation")

        panneaux = ttk.Frame(espace, style="App.TFrame")
        panneaux.grid(row=1, column=0, sticky="nsew")
        panneaux.columnconfigure(0, weight=3, uniform="panneaux")
        panneaux.columnconfigure(1, weight=2, uniform="panneaux")
        panneaux.rowconfigure(0, weight=1)

        composition = ttk.Frame(panneaux, style="Carte.TFrame", padding=(18, 12))
        composition.grid(row=0, column=0, sticky="nsew", padx=(0, 7))
        composition.columnconfigure(0, weight=1)
        composition.rowconfigure(2, weight=1)
        ttk.Label(composition, text="Requête", style="Panneau.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Separator(composition).grid(row=1, column=0, sticky="ew", pady=(10, 12))
        self.services = ttk.Notebook(composition, style="Formulaire.TNotebook")
        self.services.grid(row=2, column=0, sticky="nsew")
        self.formulaires = []
        self.boutons_services = []
        for index, (nom, (port, actions)) in enumerate(SERVICES.items()):
            formulaire = Formulaire(self.services, port, actions, self.signaler_erreur)
            self.services.add(formulaire, text=nom)
            self.formulaires.append(formulaire)
            bouton = ttk.Button(navigation, text=nom, style="Service.TButton",
                                command=lambda onglet=index: self.services.select(onglet))
            bouton.grid(row=0, column=index, sticky="ew", padx=(0, 8 if index < 2 else 0))
            self.boutons_services.append(bouton)
        self.services.bind("<<NotebookTabChanged>>", self.afficher_adresse)

        pied = ttk.Frame(composition, style="Panel.TFrame")
        pied.grid(row=3, column=0, sticky="ew")
        pied.columnconfigure(0, weight=1)
        ttk.Separator(pied).grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        ttk.Label(pied, text="Ctrl + Entrée", style="Aide.TLabel").grid(row=1, column=0, sticky="w")
        self.bouton = ttk.Button(pied, text="Envoyer", style="Envoi.TButton", command=self.soumettre)
        self.bouton.grid(row=1, column=1, sticky="e")

        panneau = ttk.Frame(panneaux, style="Carte.TFrame", padding=(18, 12))
        panneau.grid(row=0, column=1, sticky="nsew", padx=(7, 0))
        panneau.columnconfigure(0, weight=1)
        panneau.rowconfigure(3, weight=1)
        titre_resultats = ttk.Frame(panneau, style="Panel.TFrame")
        titre_resultats.grid(row=0, column=0, sticky="ew")
        titre_resultats.columnconfigure(1, weight=1)
        ttk.Label(titre_resultats, text="Résultat", style="Panneau.TLabel").grid(row=0, column=0, sticky="w")
        self.statut = ttk.Label(titre_resultats, text="Aucune requête envoyée", style="Statut.TLabel", padding=(8, 3))
        self.statut.grid(row=0, column=1, sticky="e", padx=(6, 0))
        titre_resultats.bind("<Configure>", lambda e: self.statut.configure(wraplength=max(
            1, e.width - titre_resultats.grid_bbox(0, 0)[2] - 25)))
        ttk.Separator(panneau).grid(row=1, column=0, sticky="ew", pady=(10, 12))
        onglets = ttk.Frame(panneau, style="Panel.TFrame")
        onglets.grid(row=2, column=0, sticky="ew", pady=(0, 7))
        self.resultats = ttk.Notebook(panneau, style="Formulaire.TNotebook")
        self.resultats.grid(row=3, column=0, sticky="nsew")
        self.reponse = self.ajouter_onglet_texte("Réponse")
        self.requete = self.ajouter_onglet_texte("Requête envoyée")
        self.boutons_resultats = []
        for index, nom in enumerate(("Réponse", "Requête envoyée")):
            bouton = ttk.Button(onglets, text=nom, style="Onglet.TButton",
                                command=lambda onglet=index: self.resultats.select(onglet))
            bouton.pack(side="left", padx=(0, 6))
            self.boutons_resultats.append(bouton)
        self.resultats.bind("<<NotebookTabChanged>>", self.afficher_onglet_resultats)

        fenetre.bind("<Control-Return>", self.soumettre)
        fenetre.bind("<MouseWheel>", self.defiler_formulaire)
        fenetre.bind("<FocusIn>", self.montrer_champ)
        self.afficher_adresse()
        self.afficher_onglet_resultats()

    def defiler_formulaire(self, event):
        vue = self.formulaire.vue
        cible = self.fenetre.winfo_containing(event.x_root, event.y_root)
        if (cible is not None and (cible == vue or str(cible).startswith(f"{vue}."))
                and cible.winfo_class() not in ("TCombobox", "Treeview") and vue.yview() != (0.0, 1.0)):
            vue.yview_scroll(-1 if event.delta > 0 else 1, "units")

    def montrer_champ(self, event):
        vue = self.formulaire.vue
        if not str(event.widget).startswith(f"{vue}.") or vue.yview() == (0.0, 1.0):
            return
        haut = event.widget.winfo_rooty() - vue.winfo_rooty()
        bas = haut + event.widget.winfo_height()
        decalage = min(0, haut) + max(0, bas - vue.winfo_height())
        if decalage:
            vue.yview_moveto((vue.canvasy(0) + decalage) / max(1, vue.bbox("all")[3]))

    def configurer_style(self):
        style = ttk.Style(self.fenetre)
        style.theme_use("clam")
        style.configure(".", font=("Segoe UI", 11), foreground=TEXTE, background=SURFACE,
                        bordercolor=BORDURE, lightcolor=BORDURE, darkcolor=BORDURE)
        style.configure("App.TFrame", background=FOND)
        style.configure("Entete.TFrame", background=FOND)
        style.configure("Panel.TFrame", background=SURFACE)
        style.configure("Carte.TFrame", background=SURFACE, borderwidth=1, relief="solid")
        style.configure("Marque.TLabel", foreground=SURFACE, background=ACCENT, font=("Consolas", 17, "bold"))
        style.configure("Titre.TLabel", background=FOND, foreground=TEXTE, font=("Segoe UI", 24, "bold"))
        style.configure("Panneau.TLabel", background=SURFACE, font=("Segoe UI", 17, "bold"))
        style.configure("Champ.TLabel", foreground=TEXTE, font=("Segoe UI Semibold", 13))
        style.configure("Adresse.TLabel", background="#e8e8e1", foreground=TEXTE, font=("Consolas", 11))
        style.configure("Aide.TLabel", foreground=SECONDAIRE)

        style.configure("Statut.TLabel", background="#efefea", foreground=SECONDAIRE)
        style.configure("Succes.TLabel", background="#e0f6ed", foreground="#09634f", font=("Segoe UI", 10, "bold"))
        style.configure("Erreur.TLabel", background="#fce8ee", foreground="#9c2b43", font=("Segoe UI", 10, "bold"))
        for methode, (couleur, teinte) in COULEURS_METHODES.items():
            style.configure(f"{methode}.TLabel", background=teinte, foreground=couleur, font=("Consolas", 10, "bold"))

        style.layout("Formulaire.TNotebook", [("Notebook.client", {"sticky": "nsew"})])
        style.layout("Formulaire.TNotebook.Tab", [])
        style.configure("Formulaire.TNotebook", background=SURFACE, borderwidth=0, padding=0,
                        bordercolor=SURFACE, lightcolor=SURFACE, darkcolor=SURFACE)

        style.configure("TEntry", padding=(12, 9), fieldbackground=CONSOLE, borderwidth=1, relief="flat")
        style.map("TEntry", bordercolor=[("focus", ACCENT)], fieldbackground=[("focus", SURFACE)])
        style.configure("TCombobox", padding=(12, 9), borderwidth=1, relief="flat", arrowsize=14)
        style.map("TCombobox", foreground=[("readonly", TEXTE)], fieldbackground=[("readonly", CONSOLE)],
                  selectbackground=[("readonly", CONSOLE)], selectforeground=[("readonly", TEXTE)],
                  bordercolor=[("focus", ACCENT)], arrowcolor=[("readonly", TEXTE)])
        self.fenetre.option_add("*TCombobox*Listbox.font", POLICE_CHAMP)
        self.fenetre.option_add("*TCombobox*Listbox.background", SURFACE)
        self.fenetre.option_add("*TCombobox*Listbox.foreground", TEXTE)
        self.fenetre.option_add("*TCombobox*Listbox.selectBackground", ACCENT_CLAIR)
        self.fenetre.option_add("*TCombobox*Listbox.selectForeground", TEXTE)

        style.configure("TButton", padding=(10, 6), background="#eeeee9", relief="flat", borderwidth=0)
        style.map("TButton", background=[("active", "#dedfd5")])
        style.configure("Onglet.TButton", background=SURFACE, foreground=SECONDAIRE, padding=(10, 6))
        style.map("Onglet.TButton", background=[("selected", ACCENT_CLAIR), ("active", FOND)],
                  foreground=[("selected", ACCENT)])
        style.configure("Service.TButton", background=SURFACE, foreground=TEXTE,
                        anchor="center", padding=(14, 10), font=("Segoe UI Semibold", 13))
        style.map("Service.TButton", background=[("selected", TEXTE), ("active", "#e4e4dc")],
                  foreground=[("selected", SURFACE)])
        style.configure("Envoi.TButton", padding=(25, 10), background=ACCENT, foreground=SURFACE,
                        font=("Segoe UI Semibold", 13))
        style.map("Envoi.TButton", background=[("disabled", SECONDAIRE), ("active", "#91321d")],
                  foreground=[("disabled", SURFACE), ("active", SURFACE)])

        style.configure("Lignes.TFrame", background=CONSOLE)
        style.configure("Lignes.TLabel", background=CONSOLE)
        style.configure("Section.TLabel", background=CONSOLE, font=("Segoe UI Semibold", 13))
        style.configure("Ajouter.TButton", background=ACCENT_CLAIR, foreground=ACCENT)
        style.map("Ajouter.TButton", background=[("active", "#f4d5c7")])
        style.configure("Treeview", rowheight=self.fenetre.winfo_pixels("19p"), fieldbackground=SURFACE, borderwidth=0)
        style.configure("Treeview.Heading", background="#eaeae3", foreground=TEXTE, padding=(7, 4),
                        relief="flat", font=("Segoe UI Semibold", 11))
        style.map("Treeview", background=[("selected", TEXTE)], foreground=[("selected", SURFACE)])
        style.configure("TSeparator", background=BORDURE)
        style.configure("Vertical.TScrollbar", background="#bebfb3", troughcolor=CONSOLE,
                        borderwidth=0, arrowsize=10, gripcount=0)
        style.layout("Console.Vertical.TScrollbar", [
            ("Vertical.Scrollbar.trough", {"sticky": "nsew", "children": [
                ("Vertical.Scrollbar.thumb", {"sticky": "nsew", "expand": 1})
            ]})
        ])
        style.configure("Console.Vertical.TScrollbar", background="#c5c6bb", troughcolor=CONSOLE,
                        bordercolor=CONSOLE, lightcolor=CONSOLE, darkcolor=CONSOLE, width=11)
        style.map("Console.Vertical.TScrollbar", background=[("active", SECONDAIRE)])

    def ajouter_onglet_texte(self, libelle):
        onglet = ttk.Frame(self.resultats, style="Panel.TFrame")
        onglet.rowconfigure(0, weight=1)
        onglet.columnconfigure(0, weight=1)
        texte = tk.Text(onglet, font=("Consolas", 12), background=CONSOLE, foreground=TEXTE,
                        selectbackground="#424b40", selectforeground=SURFACE, padx=14, pady=12,
                        state="disabled", wrap="word", borderwidth=0, highlightthickness=0, width=1, height=1)
        texte.tag_configure("cle", foreground="#70394c")
        texte.tag_configure("chaine", foreground="#266749")
        texte.tag_configure("nombre", foreground="#9d471e")
        texte.tag_configure("litteral", foreground="#4d568b")
        texte.grid(row=0, column=0, sticky="nsew")
        defiler = ttk.Scrollbar(onglet, orient="vertical", style="Console.Vertical.TScrollbar", command=texte.yview)
        defiler.grid(row=0, column=1, sticky="ns")
        texte.configure(yscrollcommand=defiler.set)
        self.resultats.add(onglet, text=libelle)
        return texte

    @property
    def formulaire(self):
        return self.formulaires[self.services.index("current")]

    def afficher_adresse(self, event=None):
        index = self.services.index("current")
        self.adresse.configure(text=f"localhost:{self.formulaire.port}")
        for position, bouton in enumerate(self.boutons_services):
            bouton.state(["selected" if position == index else "!selected"])

    def afficher_onglet_resultats(self, event=None):
        index = self.resultats.index("current")
        for position, bouton in enumerate(self.boutons_resultats):
            bouton.state(["selected" if position == index else "!selected"])

    @staticmethod
    def afficher(widget, texte):
        widget.configure(state="normal")
        widget.delete("1.0", "end")
        curseur = 0
        for jeton in JETONS_JSON.finditer(texte[:40000]):
            widget.insert("end", texte[curseur:jeton.start()])
            widget.insert("end", jeton.group(), jeton.lastgroup)
            curseur = jeton.end()
        widget.insert("end", texte[curseur:])
        widget.configure(state="disabled")

    def signaler_erreur(self, message):
        self.statut.configure(text="Formulaire incomplet ou invalide", style="Erreur.TLabel")
        self.afficher(self.reponse, message)
        self.resultats.select(0)

    def soumettre(self, event=None):
        if self.bouton.instate(["disabled"]):
            return
        try:
            url, corps = self.formulaire.lire()
        except ValueError as erreur:
            self.signaler_erreur(str(erreur))
            return
        methode = self.formulaire.action.methode
        apercu = f"{methode} {url}"
        if corps is not None:
            apercu += f"\nContent-Type: application/json\n\n{json_formate(corps)}"
        self.afficher(self.requete, apercu)
        self.afficher(self.reponse, "")
        self.resultats.select(0)
        self.statut.configure(text="Envoi en cours…", style="Statut.TLabel")
        self.bouton.state(["disabled"])
        Thread(target=envoyer, args=(methode, url, corps, self.reponses), daemon=True).start()
        self.fenetre.after(75, self.afficher_reponse)

    def afficher_reponse(self):
        try:
            code, statut, contenu = self.reponses.get_nowait()
        except Empty:
            self.fenetre.after(75, self.afficher_reponse)
            return
        style = "Succes.TLabel" if code is not None and 200 <= code < 300 else "Erreur.TLabel"
        self.statut.configure(text=statut, style=style)
        if contenu.strip():
            try:
                contenu = json_formate(json.loads(contenu))
            except ValueError:
                pass
        else:
            contenu = "Réponse vide."
        self.afficher(self.reponse, contenu)
        self.bouton.state(["!disabled"])


def activer_rendu_natif():
    if sys.platform == "win32":
        from ctypes import c_void_p, windll

        # Le thread Tk dessine directement aux DPI du moniteur, avant la création de la fenêtre.
        try:
            if windll.user32.SetThreadDpiAwarenessContext(c_void_p(-4)):
                return
        except AttributeError:
            pass
        windll.user32.SetProcessDPIAware()


if __name__ == "__main__":
    activer_rendu_natif()
    fenetre = tk.Tk()
    Application(fenetre)
    fenetre.mainloop()

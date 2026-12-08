import json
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


class LignesCommande(ttk.LabelFrame):
    def __init__(self, parent, signaler_erreur):
        super().__init__(parent, text="Articles de la commande", padding=10)
        self.signaler_erreur = signaler_erreur
        self.article = tk.StringVar()
        self.quantite = tk.StringVar()
        self.columnconfigure((0, 1), weight=1)

        ttk.Label(self, text="Identifiant de l’article", style="Panel.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(self, text="Quantité demandée", style="Panel.TLabel").grid(row=0, column=1, sticky="w", padx=8)
        self.saisie_article = ttk.Entry(self, textvariable=self.article, width=11)
        self.saisie_article.grid(row=1, column=0, sticky="ew")
        saisie_quantite = ttk.Entry(self, textvariable=self.quantite, width=10)
        saisie_quantite.grid(row=1, column=1, sticky="ew", padx=8)
        saisie_quantite.bind("<Return>", self.ajouter)

        self.table = ttk.Treeview(self, columns=("article", "quantite"), show="headings", height=4)
        self.table.heading("article", text="Article")
        self.table.heading("quantite", text="Quantité")
        self.table.column("article", width=90, minwidth=55)
        self.table.column("quantite", width=90, minwidth=65, anchor="e")
        self.table.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(10, 4))
        defiler = ttk.Scrollbar(self, orient="vertical", command=self.table.yview)
        defiler.grid(row=2, column=2, sticky="ns", pady=(10, 4))
        self.table.configure(yscrollcommand=defiler.set)
        ttk.Button(self, text="Retirer la sélection", command=self.retirer).grid(
            row=3, column=0, sticky="w")
        ttk.Button(self, text="Ajouter la ligne", command=self.ajouter).grid(
            row=3, column=1, sticky="e")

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
        super().__init__(parent, style="Panel.TFrame", padding=18)
        self.port = port
        self.actions = {action.libelle: action for action in actions}
        self.signaler_erreur = signaler_erreur
        self.columnconfigure(0, weight=1)

        ttk.Label(self, text="Action", style="Panel.TLabel").grid(row=0, column=0, sticky="w")
        self.choix = ttk.Combobox(self, values=list(self.actions), state="readonly")
        self.choix.grid(row=1, column=0, sticky="ew", pady=(5, 14))
        self.choix.current(0)
        self.choix.bind("<<ComboboxSelected>>", self.afficher_action)
        self.zone = ttk.Frame(self, style="Panel.TFrame")
        self.zone.columnconfigure(1, weight=1)
        self.zone.grid(row=2, column=0, sticky="nsew")
        self.afficher_action()

    @property
    def action(self):
        return self.actions[self.choix.get()]

    def afficher_action(self, event=None):
        for widget in self.zone.winfo_children():
            widget.destroy()
        self.saisies = {}
        self.lignes = None
        for ligne, champ in enumerate(self.action.champs):
            libelle = f"{champ.libelle} (facultatif)" if champ.facultatif else champ.libelle
            ttk.Label(self.zone, text=libelle, style="Panel.TLabel").grid(
                row=ligne, column=0, sticky="w", padx=(0, 10), pady=(0, 8))
            valeur = tk.StringVar()
            self.saisies[champ.cle] = valeur
            ttk.Entry(self.zone, textvariable=valeur).grid(row=ligne, column=1, sticky="ew", pady=(0, 8))
            if champ.type == "uuid":
                valeur.set(str(uuid4()))
                ttk.Button(self.zone, text="Générer", command=lambda var=valeur: var.set(str(uuid4()))).grid(
                    row=ligne, column=2, padx=(8, 0), pady=(0, 8))
        if self.action.lignes_commande:
            self.lignes = LignesCommande(self.zone, self.signaler_erreur)
            self.lignes.grid(row=len(self.action.champs), column=0, columnspan=3, sticky="ew", pady=(4, 0))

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
        fenetre.geometry("1060x680")
        fenetre.minsize(890, 645)
        fenetre.configure(background="#eef2f8")
        fenetre.columnconfigure(0, weight=1)
        fenetre.rowconfigure(1, weight=1)
        self.configurer_style()

        entete = ttk.Frame(fenetre, style="App.TFrame", padding=(24, 19, 24, 17))
        entete.grid(row=0, column=0, sticky="ew")
        ttk.Label(entete, text="Requêtes SOA", style="Titre.TLabel").pack(side="left")
        self.adresse = ttk.Label(entete, style="Adresse.TLabel")
        self.adresse.pack(side="right")

        espace = ttk.Frame(fenetre, style="App.TFrame", padding=(24, 0, 24, 20))
        espace.grid(row=1, column=0, sticky="nsew")
        espace.columnconfigure(0, weight=5, minsize=392)
        espace.columnconfigure(1, weight=6, minsize=388)
        espace.rowconfigure(0, weight=1)

        self.services = ttk.Notebook(espace)
        self.services.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        self.formulaires = []
        for nom, (port, actions) in SERVICES.items():
            formulaire = Formulaire(self.services, port, actions, self.signaler_erreur)
            self.services.add(formulaire, text=nom)
            self.formulaires.append(formulaire)
        self.services.bind("<<NotebookTabChanged>>", self.afficher_adresse)

        panneau = ttk.Frame(espace, style="Panel.TFrame", padding=14)
        panneau.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        panneau.columnconfigure(0, weight=1)
        panneau.rowconfigure(1, weight=1)
        self.statut = ttk.Label(panneau, text="Aucune requête envoyée", style="Statut.TLabel", padding=(0, 0, 0, 12))
        self.statut.grid(row=0, column=0, sticky="w")
        self.resultats = ttk.Notebook(panneau)
        self.resultats.grid(row=1, column=0, sticky="nsew")
        self.reponse = self.ajouter_onglet_texte("Réponse")
        self.requete = self.ajouter_onglet_texte("Requête envoyée")

        self.bouton = ttk.Button(espace, text="Envoyer", style="Action.TButton", command=self.soumettre)
        self.bouton.grid(row=1, column=0, sticky="e", padx=(0, 8), pady=(12, 0))
        fenetre.bind("<Control-Return>", self.soumettre)
        self.afficher_adresse()

    def configurer_style(self):
        style = ttk.Style(self.fenetre)
        style.theme_use("clam")
        style.configure(".", font=("Segoe UI", 10), foreground="#142239", background="#ffffff")
        style.configure("App.TFrame", background="#eef2f8")
        style.configure("Panel.TFrame", background="#ffffff")
        style.configure("Panel.TLabel", background="#ffffff")
        style.configure("Titre.TLabel", background="#eef2f8", font=("Segoe UI", 24, "bold"))
        style.configure("Adresse.TLabel", background="#eef2f8", foreground="#405473", font=("Consolas", 11))
        style.configure("Statut.TLabel", background="#ffffff", font=("Segoe UI", 11, "bold"))
        style.configure("Succes.TLabel", background="#ffffff", foreground="#156549", font=("Segoe UI", 11, "bold"))
        style.configure("Erreur.TLabel", background="#ffffff", foreground="#a02a3b", font=("Segoe UI", 11, "bold"))
        style.configure("TNotebook", background="#eef2f8", borderwidth=0)
        style.configure("TNotebook.Tab", padding=(15, 8))
        style.map("TNotebook.Tab", background=[("selected", "#ffffff"), ("!selected", "#e0e7f2")])
        style.configure("TEntry", padding=6)
        style.configure("TCombobox", padding=6)
        style.configure("TButton", padding=(9, 6))
        style.configure("Action.TButton", padding=(24, 9), background="#194da4", foreground="#ffffff")
        style.map("Action.TButton", background=[("disabled", "#627897"), ("active", "#123a80")],
                  foreground=[("disabled", "#ffffff"), ("active", "#ffffff")])
        style.configure("Treeview", rowheight=23, fieldbackground="#f5f7fb")

    def ajouter_onglet_texte(self, libelle):
        onglet = ttk.Frame(self.resultats, style="Panel.TFrame")
        onglet.rowconfigure(0, weight=1)
        onglet.columnconfigure(0, weight=1)
        texte = tk.Text(onglet, font=("Consolas", 11), background="#f5f7fb", foreground="#142239",
                        padx=12, pady=10, state="disabled", wrap="word", borderwidth=0, width=1, height=1)
        texte.grid(row=0, column=0, sticky="nsew")
        defiler = ttk.Scrollbar(onglet, orient="vertical", command=texte.yview)
        defiler.grid(row=0, column=1, sticky="ns")
        texte.configure(yscrollcommand=defiler.set)
        self.resultats.add(onglet, text=libelle)
        return texte

    @property
    def formulaire(self):
        return self.formulaires[self.services.index("current")]

    def afficher_adresse(self, event=None):
        self.adresse.configure(text=f"localhost:{self.formulaire.port}")

    @staticmethod
    def afficher(widget, texte):
        widget.configure(state="normal")
        widget.delete("1.0", "end")
        widget.insert("1.0", texte)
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


if __name__ == "__main__":
    fenetre = tk.Tk()
    Application(fenetre)
    fenetre.mainloop()

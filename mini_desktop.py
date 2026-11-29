#!/usr/bin/env python3
"""
Compression Projects — Studio de compression optimale (test-c).

Interface modernisee (palette bleu violace) :
  - en-tete degrade, cartes arrondies, boutons arrondis avec survol
  - onglets en pastilles (Texte / Image / Audio / Video)
  - journal lisible, barre de progression violette

Fonctionnalites inchangees :
  - techniques avec perte : PSNR >= 35 dB et SSIM >= 0.95
  - combinaison des MEILLEURES techniques pour >= 70 % de reduction
  - sortie TOUJOURS en .bin, decompression incluse
"""

import os
import sys
import time
import math
import threading
import traceback

import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk, filedialog, messagebox

try:
    from tkinterdnd2 import TkinterDnD, DND_FILES
    DND = True
except ImportError:
    DND = False

import moteur

BASE = os.path.dirname(os.path.abspath(__file__))
os.chdir(BASE)

# ---------------------------------------------------------------------------
# Palette — bleu violace
# ---------------------------------------------------------------------------

C = {
    "fond":          "#F2F1FB",   # fond general (lavande tres clair)
    "surface":       "#FFFFFF",   # cartes
    "surface_alt":   "#F8F7FF",   # survol / zones discretes
    "primaire":      "#5B4BE8",   # bleu violace principal
    "primaire_fonce": "#4433C9",
    "primaire_survol": "#4B3CD6",
    "primaire_clair": "#ECE9FF",
    "accent":        "#8B5CF6",
    "texte":         "#221F3B",
    "muet":          "#6E6B8A",
    "bordure":       "#E2DFF6",
    "succes":        "#0E9F6E",
    "attention":     "#D97706",
    "danger":        "#E02424",
    "grad_debut":    "#4F46E5",
    "grad_fin":      "#7C3AED",
    "journal_fond":  "#FBFAFF",
}

POLICE = "Segoe UI"
POLICE_MONO = "Consolas"

# Extensions texte etendues
EXT_TEXTE = (".txt", ".json", ".html", ".htm", ".xml", ".md", ".csv", ".log",
             ".py", ".js", ".css", ".ini", ".cfg", ".yml", ".yaml", ".sql", ".tex")

ONGLETS = [("texte", "📄  Texte"), ("image", "🖼️  Image"),
           ("audio", "🎵  Audio"), ("video", "🎬  Vidéo")]

EXTENSIONS = {
    "texte": "*.txt *.html *.htm *.json *.xml *.md *.csv *.log *.py *.js *.css",
    "image": "*.png *.jpg *.jpeg *.tif *.bmp *.webp",
    "audio": "*.wav *.flac *.mp3 *.ogg",
    "video": "*.mp4 *.avi *.mkv *.mov *.webm",
}


# ---------------------------------------------------------------------------
# Petits utilitaires de dessin
# ---------------------------------------------------------------------------

def points_arrondis(x1, y1, x2, y2, r):
    """Points d'un rectangle arrondi pour create_polygon(smooth=True)."""
    r = max(0.0, min(r, (x2 - x1) / 2.0, (y2 - y1) / 2.0))
    return [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r,
            x2, y2 - r, x2, y2, x2 - r, y2, x1 + r, y2,
            x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]


def melange(c1, c2, t):
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join("{:02x}".format(int(a[i] + (b[i] - a[i]) * t)) for i in range(3))


def assombrir(couleur, facteur=0.9):
    r, g, b = (int(couleur[i:i + 2], 16) for i in (1, 3, 5))
    return "#{:02x}{:02x}{:02x}".format(int(r * facteur), int(g * facteur), int(b * facteur))


def est_clair(couleur):
    r, g, b = (int(couleur[i:i + 2], 16) for i in (1, 3, 5))
    return (0.299 * r + 0.587 * g + 0.114 * b) > 190


# ---------------------------------------------------------------------------
# Widgets maison : bouton arrondi + carte arrondie
# ---------------------------------------------------------------------------

class BoutonArrondi(tk.Canvas):
    """Bouton plat, coins arrondis, survol et etat desactive."""

    STYLES = {
        "primaire":     dict(fond=C["primaire"],      texte="#FFFFFF",             bordure=C["primaire"]),
        "secondaire":   dict(fond=C["primaire_clair"], texte=C["primaire_fonce"],  bordure=C["primaire_clair"]),
        "fantome":      dict(fond=C["surface"],        texte=C["muet"],            bordure=C["bordure"]),
        "onglet":       dict(fond=C["surface"],        texte=C["muet"],            bordure=C["bordure"]),
        "onglet_actif": dict(fond=C["primaire"],       texte="#FFFFFF",            bordure=C["primaire"]),
    }

    def __init__(self, parent, texte, commande=None, style="primaire", hauteur=44,
                 largeur=None, marge_x=18, police=(POLICE, 10, "bold"), fond_parent=None,
                 icone=None):
        self._fond_parent = fond_parent or parent.cget("bg")
        super().__init__(parent, bg=self._fond_parent, highlightthickness=0,
                         height=hauteur, cursor="hand2")
        self.texte = texte
        self.commande = commande
        self.style = style
        self.marge_x = marge_x
        self.icone = icone
        self._police = tkfont.Font(font=police)
        self._police_tuple = police
        self._actif = True
        self._survol = False
        self._presse = False
        if largeur is None:
            largeur = self._police.measure(texte) + 2 * marge_x
            if icone:
                largeur += 20
        self.configure(width=largeur)
        self.bind("<Configure>", lambda e: self._dessiner())
        self.bind("<Enter>", self._entrer)
        self.bind("<Leave>", self._sortir)
        self.bind("<ButtonPress-1>", self._appuyer)
        self.bind("<ButtonRelease-1>", self._relacher)

    # --- etat ---
    def set_style(self, style):
        if style != self.style:
            self.style = style
            self._dessiner()

    def set_actif(self, actif):
        if actif != self._actif:
            self._actif = actif
            self.configure(cursor="hand2" if actif else "arrow")
            self._dessiner()

    # --- evenements ---
    def _entrer(self, _=None):
        if self._actif:
            self._survol = True
            self._dessiner()

    def _sortir(self, _=None):
        self._survol = False
        self._presse = False
        self._dessiner()

    def _appuyer(self, _=None):
        if self._actif:
            self._presse = True
            self._dessiner()

    def _relacher(self, _=None):
        if not self._actif:
            return
        clic = self._presse
        self._presse = False
        self._dessiner()
        if clic and self.commande:
            self.commande()

    # --- dessin ---
    def _dessiner(self):
        w = self.winfo_width()
        h = self.winfo_height()
        if w <= 1 or h <= 1:
            return
        st = self.STYLES[self.style]
        if not self._actif:
            fond, texte, bordure = C["surface_alt"], "#A9A6C2", C["bordure"]
        else:
            fond, texte, bordure = st["fond"], st["texte"], st["bordure"]
            clair = est_clair(fond)
            if self._presse:
                fond = assombrir(fond, 0.92 if clair else 0.86)
            elif self._survol:
                fond = assombrir(fond, 0.965 if clair else 0.9)

        self.delete("all")
        self.create_polygon(points_arrondis(1, 1, w - 1, h - 1, min(h / 2.0, 14)),
                            smooth=True, fill=fond, outline=bordure, width=1)

        largeur_texte = self._police.measure(self.texte)
        total = largeur_texte + (22 if self.icone else 0)
        x = (w - total) / 2.0
        if self.icone:
            self._dessiner_icone(x + 6, h / 2.0, texte)
            x += 22
        self.create_text(x, h / 2.0, text=self.texte, font=self._police_tuple,
                         fill=texte, anchor="w")

    def _dessiner_icone(self, cx, cy, couleur):
        """Icones vectorielles (evite les glyphes 'tofu' des emoji sur Canvas)."""
        if self.icone == "play":
            self.create_polygon(cx - 3, cy - 5, cx - 3, cy + 5, cx + 6, cy,
                                fill=couleur, outline="")
        elif self.icone == "sync":
            r = 6
            boite = (cx - r, cy - r, cx + r, cy + r)
            self.create_arc(boite, start=40, extent=120, style="arc",
                            outline=couleur, width=2)
            self.create_arc(boite, start=220, extent=120, style="arc",
                            outline=couleur, width=2)
            for angle, sens in ((160, 1), (340, 1)):
                self._fleche(cx, cy, r, angle, sens, couleur)

    def _fleche(self, cx, cy, r, angle, sens, couleur):
        a = math.radians(angle)
        px, py = cx + r * math.cos(a), cy - r * math.sin(a)
        tx, ty = -math.sin(a) * sens, -math.cos(a) * sens
        bx, by = px - tx * 4.6, py - ty * 4.6
        nx, ny = -ty * 2.8, tx * 2.8
        self.create_polygon(px, py, bx + nx, by + ny, bx - nx, by - ny,
                            fill=couleur, outline="")


class Carte(tk.Canvas):
    """Panneau arrondi qui contient un cadre interne."""

    def __init__(self, parent, largeur=None, hauteur=None, rayon=16, marge=16,
                 fond=C["surface"], bordure=C["bordure"], fond_parent=None):
        self._fond_parent = fond_parent or parent.cget("bg")
        super().__init__(parent, bg=self._fond_parent, highlightthickness=0,
                         bd=0, relief="flat")
        self.fond = fond
        self.bordure = bordure
        self.rayon = rayon
        self.marge = marge
        self.inner = tk.Frame(self, bg=fond)
        self._fenetre = self.create_window(marge, marge, anchor="nw", window=self.inner)
        if largeur is not None:
            self.configure(width=largeur)
        if hauteur is not None:
            self.configure(height=hauteur)
        self.bind("<Configure>", self._redessiner)

    def _redessiner(self, event=None):
        w = self.winfo_width()
        h = self.winfo_height()
        if w <= 2 or h <= 2:
            return
        self.delete("carte")
        self.create_polygon(points_arrondis(1, 1, w - 1, h - 1, self.rayon),
                            smooth=True, fill=self.fond, outline=self.bordure,
                            width=1, tags="carte")
        self.tag_lower("carte")
        self.itemconfigure(self._fenetre,
                           width=max(1, w - 2 * self.marge),
                           height=max(1, h - 2 * self.marge))


# ---------------------------------------------------------------------------
# Theme ttk (barre de progression / ascenseur)
# ---------------------------------------------------------------------------

def theme(root):
    st = ttk.Style()
    try:
        st.theme_use("clam")
    except Exception:
        pass
    st.configure("Violet.Horizontal.TProgressbar",
                 troughcolor=C["primaire_clair"], background=C["primaire"],
                 bordercolor=C["primaire_clair"], lightcolor=C["primaire"],
                 darkcolor=C["primaire"], thickness=10, borderwidth=0)
    st.configure("Violet.Vertical.TScrollbar",
                 background=C["bordure"], troughcolor=C["journal_fond"],
                 bordercolor=C["journal_fond"], arrowcolor=C["muet"],
                 borderwidth=0, arrowsize=12, width=10)
    st.map("Violet.Vertical.TScrollbar",
           background=[("active", C["primaire_clair"])])


_BASE = TkinterDnD.Tk if DND else tk.Tk


class MiniDesktop(_BASE):
    def __init__(self):
        super().__init__()
        self.title("Compression Projects — Studio de compression optimale")
        self.geometry("1300x690")
        self.minsize(1100, 640)
        self.configure(bg=C["fond"])
        self._occupe = False
        self._btns_action = []
        theme(self)

        # --- en-tete degrade ---
        self.entete = tk.Canvas(self, height=92, bg=C["grad_debut"], highlightthickness=0)
        self.entete.pack(fill="x")
        self._police_titre = tkfont.Font(family=POLICE, size=20, weight="bold")
        self._police_sous = tkfont.Font(family=POLICE, size=9)
        self._police_pastille = tkfont.Font(family=POLICE, size=8, weight="bold")
        self.entete.bind("<Configure>", self._dessiner_entete)

        # --- onglets en pastilles ---
        barre = tk.Frame(self, bg=C["fond"])
        barre.pack(fill="x", padx=20, pady=(12, 2))
        self.onglets = {}
        for cle, titre in ONGLETS:
            b = BoutonArrondi(barre, titre, commande=lambda c=cle: self._choisir(c),
                              style="onglet", hauteur=36, marge_x=14,
                              fond_parent=C["fond"])
            b.pack(side="left", padx=(0, 8))
            self.onglets[cle] = b

        # --- pages ---
        self.conteneur = tk.Frame(self, bg=C["fond"])
        self.conteneur.pack(fill="both", expand=True, padx=20, pady=(6, 0))
        self.pages, self.vars, self.logs = {}, {}, {}
        for cle, _ in ONGLETS:
            self.pages[cle] = tk.Frame(self.conteneur, bg=C["fond"])
        for cle, _ in ONGLETS:
            self._construire(cle)
        self._choisir("texte")

        # --- progression ---
        carte_p = Carte(self, hauteur=78, marge=14, rayon=14)
        carte_p.pack(fill="x", padx=20, pady=(10, 6))
        ligne = tk.Frame(carte_p.inner, bg=C["surface"])
        ligne.pack(fill="x")
        self.plab = tk.Label(ligne, text="Prêt à compresser", font=(POLICE, 9, "bold"),
                             fg=C["succes"], bg=C["surface"], anchor="w")
        self.plab.pack(side="left")
        self.ppct = tk.Label(ligne, text="0 %", font=(POLICE, 9),
                             fg=C["muet"], bg=C["surface"])
        self.ppct.pack(side="right")
        self.pbar = ttk.Progressbar(carte_p.inner, style="Violet.Horizontal.TProgressbar",
                                    mode="determinate", maximum=100, value=0)
        self.pbar.pack(fill="x", pady=(6, 0))

        # --- barre d'etat ---
        pied = tk.Frame(self, bg=C["fond"])
        pied.pack(fill="x", padx=22, pady=(0, 10))
        tk.Label(pied, text="●", font=(POLICE, 9), fg=C["primaire"], bg=C["fond"]
                 ).pack(side="left")
        self.statut = tk.StringVar(value="Prêt")
        tk.Label(pied, textvariable=self.statut, font=(POLICE, 9),
                 fg=C["muet"], bg=C["fond"]).pack(side="left", padx=(6, 0))
        tk.Label(pied, text="Sortie .bin  •  PSNR ≥ 35 dB  •  SSIM ≥ 0.95",
                 font=(POLICE, 8), fg=C["muet"], bg=C["fond"]).pack(side="right")

        # --- glisser-deposer ---
        if DND:
            for w in [self, self.conteneur] + list(self.pages.values()):
                try:
                    w.drop_target_register(DND_FILES)
                    w.dnd_bind("<<Drop>>", self._drop)
                except Exception:
                    pass

        # --- raccourcis clavier ---
        self.bind("<Control-o>", lambda e: self._parcourir(self.onglet_actif))
        self.bind("<F5>", lambda e: self._lancer(self.onglet_actif))

    # ------------------------------------------------------------------
    # Dessin de l'en-tete
    # ------------------------------------------------------------------
    def _dessiner_entete(self, event=None):
        cv = self.entete
        w, h = cv.winfo_width(), cv.winfo_height()
        if w <= 1:
            return
        cv.delete("all")
        for x in range(w):
            cv.create_line(x, 0, x, h,
                           fill=melange(C["grad_debut"], C["grad_fin"], x / max(1, w - 1)))

        # icone "compression" : carre arrondi + barres decroissantes
        cv.create_polygon(points_arrondis(22, 22, 70, 70, 14), smooth=True,
                          fill="", outline="#FFFFFF", width=2)
        for y, demi in ((34, 17), (46, 11), (58, 5)):
            cv.create_polygon(points_arrondis(46 - demi, y - 3, 46 + demi, y + 3, 3),
                              smooth=True, fill="#FFFFFF", outline="")

        cv.create_text(84, 34, text="Compression Projects", font=self._police_titre,
                       fill="#FFFFFF", anchor="w")
        cv.create_text(84, 60,
                       text="Studio de compression optimale — qualité contrôlée, ≥ 70 % de réduction",
                       font=self._police_sous, fill="#DCD8FF", anchor="w")

        x_droit = w - 20
        for texte in ("Sortie .bin", "Décompression", "Glisser-déposer"):
            largeur = self._police_pastille.measure(texte) + 26
            x1 = x_droit - largeur
            if x1 < 620:
                break
            cv.create_polygon(points_arrondis(x1, 30, x_droit, 58, 14), smooth=True,
                              fill=C["primaire_clair"], outline="")
            cv.create_text((x1 + x_droit) / 2, 44, text=texte,
                           font=self._police_pastille, fill=C["primaire_fonce"])
            x_droit = x1 - 10

    # ------------------------------------------------------------------
    # Construction d'un onglet
    # ------------------------------------------------------------------
    def _construire(self, cle):
        page = self.pages[cle]
        corps = tk.Frame(page, bg=C["fond"])
        corps.pack(fill="both", expand=True, pady=(4, 0))

        # ----- colonne de gauche : fichier + actions -----
        carte_g = Carte(corps, largeur=326, marge=16, rayon=16)
        carte_g.pack(side="left", fill="y", padx=(0, 14))
        g = carte_g.inner

        tk.Label(g, text="FICHIER SOURCE", font=(POLICE, 8, "bold"),
                 fg=C["muet"], bg=C["surface"]).pack(anchor="w")
        v = tk.StringVar()
        self.vars[cle] = v
        v.trace_add("write", lambda *a, c=cle: self._maj_fichier(c))
        tk.Entry(g, textvariable=v, font=(POLICE, 10), bd=0, relief="flat",
                 bg=C["surface"], fg=C["texte"], insertbackground=C["primaire"],
                 highlightthickness=1, highlightbackground=C["bordure"],
                 highlightcolor=C["primaire"]
                 ).pack(fill="x", pady=(5, 6), ipady=6, ipadx=6)

        ligne = tk.Frame(g, bg=C["surface"])
        ligne.pack(fill="x")
        BoutonArrondi(ligne, "📂  Parcourir", style="secondaire", hauteur=36, marge_x=10,
                      commande=lambda c=cle: self._parcourir(c)
                      ).pack(side="left", fill="x", expand=True)
        BoutonArrondi(ligne, "✕", style="fantome", hauteur=36, largeur=42, marge_x=0,
                      commande=lambda c=cle: self.vars[c].set("")
                      ).pack(side="left", padx=(8, 0))

        exts = EXTENSIONS[cle].replace("*.", ".")
        tk.Label(g, text="Formats acceptés : " + exts, font=(POLICE, 8),
                 fg=C["muet"], bg=C["surface"], justify="left", wraplength=280
                 ).pack(anchor="w", pady=(6, 0))

        tk.Frame(g, bg=C["bordure"], height=1).pack(fill="x", pady=8)

        tk.Label(g, text="ACTIONS", font=(POLICE, 8, "bold"),
                 fg=C["muet"], bg=C["surface"]).pack(anchor="w")
        btn_c = BoutonArrondi(g, "Compresser", style="primaire", hauteur=44, marge_x=0,
                              icone="play", commande=lambda c=cle: self._lancer(c))
        btn_c.pack(fill="x", pady=(6, 6))
        btn_d = BoutonArrondi(g, "Décompresser un .bin", style="secondaire",
                              hauteur=40, marge_x=0, icone="sync",
                              commande=self._decompresser)
        btn_d.pack(fill="x")
        self._btns_action.extend([btn_c, btn_d])

        tk.Frame(g, bg=C["bordure"], height=1).pack(fill="x", pady=8)

        tk.Label(g, text="ACCÈS RAPIDE", font=(POLICE, 8, "bold"),
                 fg=C["muet"], bg=C["surface"]).pack(anchor="w")
        ligne2 = tk.Frame(g, bg=C["surface"])
        ligne2.pack(fill="x", pady=(6, 0))
        BoutonArrondi(ligne2, "Dossier .bin", style="fantome", hauteur=34, marge_x=8,
                      commande=self._ouvrir_bin).pack(side="left", fill="x", expand=True)
        BoutonArrondi(ligne2, "Restaurés", style="fantome", hauteur=34, marge_x=8,
                      commande=self._ouvrir_restaures
                      ).pack(side="left", fill="x", expand=True, padx=(8, 0))

        tk.Label(g, text="Astuce : glissez-déposez un fichier directement "
                         "dans la fenêtre pour le sélectionner.",
                 font=(POLICE, 8), fg=C["muet"], bg=C["surface_alt"],
                 justify="left", wraplength=250, padx=10, pady=8
                 ).pack(side="bottom", fill="x", pady=(12, 0))

        # ----- colonne de droite : resultats -----
        carte_d = Carte(corps, marge=16, rayon=16)
        carte_d.pack(side="left", fill="both", expand=True)
        d = carte_d.inner

        tete = tk.Frame(d, bg=C["surface"])
        tete.pack(fill="x")
        tk.Label(tete, text="Résultats", font=(POLICE, 12, "bold"),
                 fg=C["texte"], bg=C["surface"]).pack(side="left")
        tk.Label(tete, text="journal d'exécution", font=(POLICE, 8),
                 fg=C["muet"], bg=C["surface_alt"], padx=8, pady=3
                 ).pack(side="right")

        zone = tk.Frame(d, bg=C["journal_fond"], highlightthickness=1,
                        highlightbackground=C["bordure"])
        zone.pack(fill="both", expand=True, pady=(10, 0))
        log = tk.Text(zone, wrap="word", font=(POLICE_MONO, 10), bd=0, relief="flat",
                      bg=C["journal_fond"], fg=C["texte"], padx=12, pady=10,
                      spacing1=1, spacing3=2, insertbackground=C["primaire"],
                      selectbackground=C["primaire_clair"], selectforeground=C["texte"])
        asc = ttk.Scrollbar(zone, orient="vertical", command=log.yview,
                            style="Violet.Vertical.TScrollbar")
        log.configure(yscrollcommand=asc.set)
        asc.pack(side="right", fill="y")
        log.pack(side="left", fill="both", expand=True)
        log.tag_config("vert", foreground=C["succes"])
        log.tag_config("orange", foreground=C["attention"])
        log.tag_config("rouge", foreground=C["danger"])
        log.tag_config("violet", foreground=C["accent"])
        log.tag_config("muet", foreground=C["muet"])
        log.tag_config("titre", foreground=C["primaire_fonce"],
                       font=(POLICE_MONO, 10, "bold"))
        self.logs[cle] = log
        self._log(cle, "Choisissez un fichier puis lancez COMPRESSER.\n"
                       "Le programme combine les meilleures techniques ≥ 70 %.\n"
                       "DÉCOMPRESSER restaure un fichier .bin.\n", "muet")

    # ------------------------------------------------------------------
    # Onglets
    # ------------------------------------------------------------------
    def _choisir(self, cle):
        for k, page in self.pages.items():
            if k == cle:
                page.pack(fill="both", expand=True)
            else:
                page.pack_forget()
        for k, b in self.onglets.items():
            b.set_style("onglet_actif" if k == cle else "onglet")
        self.onglet_actif = cle

    def _bloquer(self, bloque):
        for b in self._btns_action:
            b.set_actif(not bloque)

    @staticmethod
    def _taille_lisible(octets):
        for unite in ("o", "Ko", "Mo", "Go"):
            if octets < 1024 or unite == "Go":
                return ("{:.0f} {}".format(octets, unite) if unite == "o"
                        else "{:.1f} {}".format(octets, unite))
            octets /= 1024.0

    def _maj_fichier(self, cle):
        chemin = self.vars[cle].get().strip()
        if chemin and os.path.exists(chemin):
            self.statut.set("{}  •  {}".format(os.path.basename(chemin),
                                               self._taille_lisible(os.path.getsize(chemin))))
        else:
            self.statut.set("Prêt")

    # ------------------------------------------------------------------
    # Journal / progression
    # ------------------------------------------------------------------
    def _log(self, cle, msg, tag=None):
        log = self.logs.get(cle) or self.logs.get(self.onglet_actif)
        if log is None:
            return
        log.insert("end", msg, tag)
        log.see("end")
        self.update_idletasks()

    def _progression(self, cle):
        def cb(etape, pct, msg):
            def maj():
                self.pbar["value"] = pct
                self.ppct.configure(text="{} %".format(pct))
                self.plab.configure(text="⏳ {} : {}".format(etape, msg),
                                    fg=C["primaire"])
                self.statut.set("{} : {}".format(etape, msg))
                self._log(cle, "[{:3d}%] {} : {}\n".format(pct, etape, msg))
            self.after(0, maj)
        return cb

    # ------------------------------------------------------------------
    # Fichiers
    # ------------------------------------------------------------------
    def _parcourir(self, cle):
        p = filedialog.askopenfilename(
            filetypes=[("Fichiers", EXTENSIONS[cle]), ("Tous", "*.*")])
        if p:
            self.vars[cle].set(p)
            self.statut.set("Fichier : " + os.path.basename(p))

    @staticmethod
    def _ouvrir_dossier(d):
        """Ouvre un dossier dans l'explorateur (Windows) ou le gestionnaire de fichiers."""
        os.makedirs(d, exist_ok=True)
        try:
            if os.name == "nt":
                os.startfile(d)
            elif sys.platform == "darwin":
                os.system('open "{}" &'.format(d))
            else:
                os.system('xdg-open "{}" 2>/dev/null &'.format(d))
        except Exception:
            pass

    def _ouvrir_bin(self):
        self._ouvrir_dossier(os.path.join(BASE, moteur.DOSSIER_BIN))

    def _ouvrir_restaures(self):
        self._ouvrir_dossier(os.path.join(BASE, moteur.DOSSIER_RESTAURES))

    def _drop(self, event):
        brut = event.data.strip()
        chemins = [brut[1:-1]] if brut.startswith("{") and brut.endswith("}") else brut.split()
        p = chemins[0] if chemins else ""
        if not os.path.exists(p):
            return
        ext = os.path.splitext(p)[1].lower()
        cle = ("texte" if ext in EXT_TEXTE else
               "image" if ext in (".png", ".jpg", ".jpeg", ".tif", ".bmp", ".webp") else
               "audio" if ext in (".wav", ".flac", ".mp3", ".ogg") else
               "video" if ext in (".mp4", ".avi", ".mkv", ".mov", ".webm") else None)
        if cle:
            self.vars[cle].set(p)
            self._choisir(cle)
            self.statut.set("📥 Déposé : " + os.path.basename(p))

    # ------------------------------------------------------------------
    # Compression
    # ------------------------------------------------------------------
    def _lancer(self, cle):
        chemin = self.vars[cle].get().strip()
        if not chemin or not os.path.exists(chemin):
            messagebox.showerror("Erreur", "Choisissez un fichier.")
            return
        if self._occupe:
            messagebox.showwarning("Occupé", "Un traitement est en cours.")
            return
        self._occupe = True
        self._bloquer(True)
        threading.Thread(target=self._traiter, args=(cle, chemin), daemon=True).start()

    def _traiter(self, cle, chemin):
        try:
            debut = time.time()
            log = lambda m, t=None: self._log(cle, m, t)
            log("\n" + "=" * 60 + "\n", "titre")
            log("COMPRESSION OPTIMALE — " + os.path.basename(chemin) + "\n", "titre")
            with open(chemin, "rb") as f:
                donnees = f.read()

            if cle == "texte":
                resultats = moteur.compresser_general(donnees, self._progression(cle))
                for r in resultats:
                    r["met"] = moteur.metriques_tableau(
                        donnees, moteur.decompresser_chaine(r["donnees"], r["nom"]))
            else:
                resultats = moteur.compresser_avec_perte(chemin, cle, self._progression(cle))
                if not resultats:
                    log("⚠ Aucune technique avec perte valide — fallback lossless\n", "orange")
                    resultats = moteur.compresser_general(donnees, self._progression(cle))
                    for r in resultats:
                        r["met"] = moteur.metriques_tableau(
                            donnees, moteur.decompresser_chaine(r["donnees"], r["nom"]))

            if not resultats:
                log("ERREUR : aucune technique reussie\n", "rouge")
                self.after(0, lambda: self._fin(False))
                return

            meilleur = resultats[0]
            ratio = meilleur["ratio"]
            reduction = 100 - ratio
            met = meilleur.get("met", {"mse": 0, "psnr": float("inf"), "ssim": 1.0})

            log("\n--- TECHNIQUES UTILISEES ---\n", "titre")
            log("  Chaîne de compression : " + meilleur["nom"] + "\n", "vert")
            log("  Techniques combinées  : " + " + ".join(meilleur["nom"].split("+")) + "\n")
            log("\n--- CLASSEMENT (meilleures combinaisons) ---\n", "titre")
            for i, r in enumerate(resultats[:8], 1):
                log("  {:2d}. {:28s}: {:6.2f}%  ({})\n".format(
                    i, r["nom"], r["ratio"], r.get("qualite", "")),
                    "vert" if r is meilleur else None)

            log("\n--- METRIQUES ---\n", "titre")
            log("  MSE  : {:.4f}\n".format(met["mse"]))
            psnr = "+∞ dB" if met["psnr"] == float("inf") else "{:.2f} dB".format(met["psnr"])
            log("  PSNR : {}  (≥35 : {})\n".format(psnr, "✓" if met["psnr"] >= 35 else "✗"),
                "vert" if met["psnr"] >= 35 else "rouge")
            log("  SSIM : {:.6f}  (≥0.95 : {})\n".format(
                met["ssim"], "✓" if met["ssim"] >= 0.95 else "✗"),
                "vert" if met["ssim"] >= 0.95 else "rouge")

            infos = {
                "type": cle, "chaine": meilleur["nom"], "ratio": ratio,
                "reduction": reduction, "metriques": met,
                "nom_original": os.path.basename(chemin),
                "codec_ext": ("ogg" if cle == "audio" else
                              "webm" if cle == "video" else ""),
            }
            out = moteur.sauvegarder_bin(meilleur["donnees"],
                                         os.path.splitext(os.path.basename(chemin))[0], infos)
            log("\n  TAUX DE COMPRESSION : {:.2f}%\n".format(ratio), "vert")
            log("  RÉDUCTION           : {:.2f}% {}\n".format(
                reduction, "✓ ≥70% ATTEINT" if reduction >= 70 else "⚠ <70%"),
                "vert" if reduction >= 70 else "orange")
            log("  TEMPS ÉCOULÉ        : {:.2f}s\n".format(time.time() - debut))
            log("  Fichier .bin        : {}\n".format(os.path.abspath(out)), "vert")

            def fin():
                self._occupe = False
                self._bloquer(False)
                self.pbar["value"] = 100
                self.ppct.configure(text="100 %")
                self.plab.configure(text="✓ Terminé — {} : {:.1f} %".format(
                    meilleur["nom"], reduction), fg=C["succes"])
                self.statut.set("Terminé")
            self.after(0, fin)
        except Exception as e:
            self._log(cle, "ERREUR : {}\n{}\n".format(e, traceback.format_exc()), "rouge")
            self.after(0, lambda: self._fin(False))

    def _fin(self, succes):
        self._occupe = False
        self._bloquer(False)
        if not succes:
            self.plab.configure(text="✗ Échec du traitement", fg=C["danger"])
            self.statut.set("Échec")

    # ------------------------------------------------------------------
    # Decompression
    # ------------------------------------------------------------------
    def _decompresser(self):
        p = filedialog.askopenfilename(
            title="Choisir un fichier .bin à décompresser",
            initialdir=os.path.join(BASE, moteur.DOSSIER_BIN),
            filetypes=[("Binaire", "*.bin"), ("Tous", "*.*")])
        if not p:
            return
        if self._occupe:
            messagebox.showwarning("Occupé", "Un traitement est en cours.")
            return
        self._occupe = True
        self._bloquer(True)
        threading.Thread(target=self._decompression_thread, args=(p,), daemon=True).start()

    def _decompression_thread(self, chemin_bin):
        try:
            debut = time.time()
            infos, _ = moteur.lire_bin(chemin_bin)
            cle = infos.get("type", "texte")
            if cle in self.pages:
                self.after(0, lambda: self._choisir(cle))
            else:
                cle = "texte"
            log = lambda m, t=None: self._log(cle, m, t)
            log("\n" + "=" * 60 + "\n", "titre")
            log("DÉCOMPRESSION — " + os.path.basename(chemin_bin) + "\n", "titre")
            log("  Chaîne utilisée : " + infos["chaine"] + "\n", "violet")
            r = moteur.decompresser_bin(chemin_bin, self._progression(cle))
            log("  Fichier restauré : {}\n".format(r["fichier"]), "vert")
            log("  TEMPS ÉCOULÉ     : {:.2f}s\n".format(time.time() - debut))

            def fin():
                self._occupe = False
                self._bloquer(False)
                self.pbar["value"] = 100
                self.ppct.configure(text="100 %")
                self.plab.configure(text="✓ Décompression terminée", fg=C["succes"])
                self.statut.set("Décompression terminée")
            self.after(0, fin)
        except Exception as e:
            self._log("texte", "ERREUR décompression : {}\n{}\n".format(
                e, traceback.format_exc()), "rouge")
            self.after(0, lambda: self._fin(False))


def main():
    app = MiniDesktop()
    app.mainloop()


if __name__ == "__main__":
    main()

"""
graphiques.py : tous les GRAPHIQUES SEABORN du dashboard.
Seaborn dessine, Matplotlib fournit le cadre, Pandas prépare les données.
Principe : chaque `panneau_*` dessine sur un `ax` donné (fonction axes-level, réutilisable dans l'affiche),
et chaque `fig_*` crée la figure autour d'un panneau.
"""
import io
import numpy as np
import pandas as pd
import seaborn as sns
import matplotlib
matplotlib.use("Agg")                                    # dessin en mémoire, sans fenêtre : indispensable pour une application web
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from matplotlib.ticker import FuncFormatter, NullFormatter, MaxNLocator
from scipy import stats

from donnees import (COULEURS, ORDRE_PAYS, GROUPES, GROUPE_COULEURS, ENCRE, ENCRE_2, GRILLE, AXE, ORANGE,
                     THEMES, INDICATEURS, ETIQUETTES, ETIQ_COURTES, formater, profils, kpi_union)
from analyses import sigma_serie, calcul_rattrapage, rangs

TAILLE_ETIQ = 10
RC = {
    "figure.dpi": 110, "savefig.dpi": 200,
    "axes.edgecolor": AXE, "grid.color": GRILLE, "axes.labelcolor": ENCRE_2,
    "xtick.color": ENCRE_2, "ytick.color": ENCRE_2, "text.color": ENCRE, "axes.titlecolor": ENCRE,
    "axes.titleweight": "bold", "axes.spines.top": False, "axes.spines.right": False, "legend.frameon": False,
}
sns.set_theme(style="whitegrid", rc=RC)                  # thème appliqué une fois pour toute l'application
CMAP_DIV = sns.diverging_palette(250, 30, l=62, s=85, center="light", as_cmap=True)


# ------------------------------------------------------------------
# Outils
# ------------------------------------------------------------------
def fmt_auto(valeur, position=None):
    if valeur == 0:
        return "0"
    texte = f"{valeur:,.0f}" if abs(valeur) >= 100 else f"{valeur:,.1f}"
    return texte.replace(",", " ")


def titrer(ax, titre, sous_titre=""):
    lignes = sous_titre.count("\n") + 1 if sous_titre else 0
    ax.set_title(titre, loc="left", fontweight="bold", fontsize=13, pad=8 if lignes == 0 else 12 + 14 * lignes)
    if sous_titre:
        ax.text(0, 1.02, sous_titre, transform=ax.transAxes, fontsize=9.5, color=ENCRE_2, va="bottom")


def ecarter(valeurs, ecart, iterations=200):
    """Écarte des positions verticales trop proches (étiquettes de fin de courbe)."""
    valeurs = np.asarray(valeurs, dtype=float)
    ordre = np.argsort(valeurs)
    pos = valeurs[ordre].copy()
    for _ in range(iterations):
        deplace = False
        for k in range(len(pos) - 1):
            manque = ecart - (pos[k + 1] - pos[k])
            if manque > 1e-9:
                pos[k] -= manque / 2
                pos[k + 1] += manque / 2
                deplace = True
        if not deplace:
            break
    res = np.empty_like(pos)
    res[ordre] = pos
    return res


def en_png(fig, dpi=150):
    """Convertit une figure en octets PNG (pour l'affichage et le téléchargement), puis la ferme pour libérer la mémoire."""
    tampon = io.BytesIO()
    fig.savefig(tampon, format="png", dpi=dpi, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return tampon.getvalue()


def _pays_presents(d):
    return [p for p in ORDRE_PAYS if p in set(d["pays"])]


def _message(ax, texte):
    ax.axis("off")
    ax.text(0.5, 0.5, texte, ha="center", va="center", fontsize=12, color=ENCRE_2, transform=ax.transAxes)


# ------------------------------------------------------------------
# Panneau 1 : Trajectoires (lineplot)
# ------------------------------------------------------------------
def panneau_trajectoires(ax, d, indicateur="pib_hab", mode="niveau", lissage=False, union=True):
    pays = _pays_presents(d)
    groupes = [g for g in ("Côtier", "Enclavé") if g in set(d["groupe"])]
    t = d[["pays", "annee", "groupe", indicateur]].rename(columns={indicateur: "valeur"}).copy()
    if lissage:                                           # moyenne mobile centrée sur 3 ans, pays par pays
        t["valeur"] = t.groupby("pays")["valeur"].transform(lambda s: s.rolling(3, min_periods=1, center=True).mean())
    a0, a1 = int(t["annee"].min()), int(t["annee"].max())
    if mode == "indice":                                  # base 100 la première année
        t["valeur"] = t["valeur"] / t.groupby("pays")["valeur"].transform("first") * 100
    moy = t.groupby("annee")["valeur"].mean()
    if mode == "ecart":                                   # écart à la moyenne simple des pays affichés
        t["valeur"] = t["valeur"] - t["annee"].map(moy)
        moy = moy * 0

    if union and mode != "ecart" and len(pays) > 1:       # moyenne simple en gris pointillé, sous les courbes
        sns.lineplot(x=moy.index, y=moy.values, color="#9a9a9a", linewidth=2, linestyle="--", ax=ax, zorder=1)
    if mode == "ecart":
        ax.axhline(0, color="#9a9a9a", linewidth=1.5, linestyle="--", zorder=1)
    sns.lineplot(data=t, x="annee", y="valeur", hue="pays", hue_order=pays, palette=COULEURS,
                 style="groupe", style_order=groupes, linewidth=2.4, legend=False, ax=ax, zorder=2)

    span = max(a1 - a0, 1)
    ax.set_xlim(a0, a1 + span * 0.22)                     # place à droite pour les noms
    ax.xaxis.set_major_locator(MaxNLocator(nbins=8, integer=True))
    ax.set_xlim(a0, a1 + span * 0.22)
    ax.set_xticks([t for t in ax.get_xticks() if a0 <= t <= a1])      # pas de graduation après la dernière année
    ax.yaxis.set_major_formatter(FuncFormatter(fmt_auto))
    ax.set_xlabel("")
    ax.set_ylabel({"niveau": "", "indice": f"Indice, {a0} = 100", "ecart": "Écart à la moyenne des pays"}[mode])

    fin = t[t["annee"] == a1].set_index("pays")["valeur"]
    noms = [p for p in pays if p in fin.index]
    vals = fin[noms].values.tolist()
    couleurs = [COULEURS[p] for p in noms]
    if union and mode == "niveau" and len(pays) > 1:
        noms.append("Moyenne"); vals.append(float(moy.iloc[-1])); couleurs.append("#9a9a9a")
    ymin, ymax = ax.get_ylim()
    pos = ecarter(vals, 0.055 * (ymax - ymin))
    for nom, y_reel, y_txt, coul in zip(noms, vals, pos, couleurs):
        ax.annotate(nom, xy=(a1, y_reel), xytext=(a1 + span * 0.03, y_txt), va="center", fontsize=TAILLE_ETIQ, color=ENCRE,
                    arrowprops=dict(arrowstyle="-", color=coul, lw=1, shrinkA=0, shrinkB=3))
        ax.plot(a1, y_reel, "o", color=coul, markersize=5)
    sous = []
    if len(groupes) == 2:
        sous.append("Trait plein : pays côtiers  ·  pointillé : pays enclavés")
    if lissage:
        sous.append("Moyenne mobile sur 3 ans")
    if mode == "ecart":
        sous.append("Zéro = moyenne simple des pays affichés")
    titrer(ax, ETIQUETTES[indicateur] if mode != "indice" else f"{ETIQUETTES[indicateur]}, indice", "\n".join(sous))


def fig_trajectoires(d, indicateur, mode="niveau", lissage=False, union=True, taille=(10, 5.6)):
    fig, ax = plt.subplots(figsize=taille)
    panneau_trajectoires(ax, d, indicateur, mode, lissage, union)
    return fig


# ------------------------------------------------------------------
# Panneau 2 : Classement (barplot)
# ------------------------------------------------------------------
def panneau_classement(ax, d, indicateur="pib_hab", annee=None, annee_ref=None):
    annee = int(d["annee"].max()) if annee is None else annee
    c = d[d["annee"] == annee].sort_values(indicateur, ascending=False)
    ordre = c["pays"].tolist()
    sns.barplot(data=c, y="pays", x=indicateur, order=ordre, color=GRILLE, errorbar=None, ax=ax)
    for barre, p in zip(ax.patches, ordre):               # chaque barre reprend la couleur de son pays
        barre.set_facecolor(COULEURS[p])
    ax.bar_label(ax.containers[0], labels=[formater(indicateur, v) for v in c[indicateur]], padding=4, fontsize=TAILLE_ETIQ, color=ENCRE)
    moyenne = c[indicateur].mean()
    ax.axvline(moyenne, color="#9a9a9a", linestyle="--", linewidth=1.3, zorder=0)
    ax.text(moyenne, len(ordre) - 0.45, " moyenne", fontsize=8.5, color="#7a7a7a", ha="left", va="bottom")
    if annee_ref is not None and annee_ref < annee and len(c) > 1:      # flèches : places gagnées ou perdues depuis l'année de référence
        r0, r1 = rangs(d, indicateur, annee_ref), rangs(d, indicateur, annee)
        etiq = []
        for p in ordre:
            dl = int(r0[p] - r1[p])
            etiq.append(f"{p}   " + (f"▲{dl}" if dl > 0 else f"▼{-dl}" if dl < 0 else "="))
        ax.set_yticks(range(len(ordre)))
        ax.set_yticklabels(etiq)
    ax.set_xlim(min(0, c[indicateur].min()) * 1.15, c[indicateur].max() * 1.18)
    ax.xaxis.set_major_formatter(FuncFormatter(fmt_auto))
    ax.grid(False, axis="y")
    ax.set_xlabel(""); ax.set_ylabel("")
    sous = ETIQUETTES[indicateur]
    if annee_ref is not None and annee_ref < annee:
        sous += f"\n▲ places gagnées, ▼ perdues depuis {annee_ref}"
    titrer(ax, f"Classement en {annee}", sous)


def fig_classement(d, indicateur, annee, annee_ref, taille=(8, 5)):
    fig, ax = plt.subplots(figsize=taille)
    panneau_classement(ax, d, indicateur, annee, annee_ref)
    return fig


# ------------------------------------------------------------------
# Panneau 3 : Preston (lineplot + scatterplot)
# ------------------------------------------------------------------
def panneau_preston(ax, d, annee=None, limites=None, avec_annee=False):
    a0 = int(d["annee"].min())
    annee = int(d["annee"].max()) if annee is None else annee
    pays = _pays_presents(d)
    jusque = d[d["annee"] <= annee]
    if limites is None:
        limites = (d["pib_hab"].min(), d["pib_hab"].max(), d["esperance_vie"].min(), d["esperance_vie"].max(),
                   d["population"].min(), d["population"].max())
    xmin, xmax, ymin_d, ymax_d, pmin, pmax = limites
    ax.set_xscale("log")
    if annee > a0:                                        # trajectoires : sort=False garde l'ordre des années, estimator=None évite toute moyenne
        sns.lineplot(data=jusque, x="pib_hab", y="esperance_vie", hue="pays", hue_order=pays, palette=COULEURS,
                     units="pays", estimator=None, sort=False, linewidth=1.6, alpha=0.9, legend=False, ax=ax)
    debut = d[d["annee"] == a0]
    sns.scatterplot(data=debut, x="pib_hab", y="esperance_vie", hue="pays", hue_order=pays, palette=COULEURS,
                    s=28, edgecolor="white", linewidth=0.6, legend=False, ax=ax)
    fin = d[d["annee"] == annee]
    sns.scatterplot(data=fin, x="pib_hab", y="esperance_vie", hue="pays", hue_order=pays, palette=COULEURS,
                    size="population", sizes=(90, 900), size_norm=(pmin, pmax),      # même échelle de taille sur toutes les images
                    edgecolor="white", linewidth=1.2, alpha=0.95, legend=False, ax=ax)
    ax.set_xlim(xmin * 0.85, xmax * 3.0)
    marge = (ymax_d - ymin_d) * 0.12 + 0.5
    ax.set_ylim(ymin_d - marge, ymax_d + marge)
    ax.set_xticks([t for t in (250, 500, 1000, 2000, 4000, 8000) if xmin * 0.8 <= t <= xmax * 1.2])
    ax.xaxis.set_major_formatter(FuncFormatter(fmt_auto))
    ax.xaxis.set_minor_formatter(NullFormatter())
    ax.set_xlabel("PIB par habitant (USD constants, échelle logarithmique)")
    ax.set_ylabel("Espérance de vie (ans)")
    fin = fin.set_index("pays").loc[pays]
    y0, y1 = ax.get_ylim()
    hauteurs = ecarter(fin["esperance_vie"].values, 0.055 * (y1 - y0))
    for p, x, y, yt in zip(pays, fin["pib_hab"], fin["esperance_vie"], hauteurs):
        ax.annotate(p, xy=(x, y), xytext=(xmax * 1.3, yt), va="center", fontsize=TAILLE_ETIQ, color=ENCRE,
                    arrowprops=dict(arrowstyle="-", color=COULEURS[p], lw=1, alpha=0.8, shrinkA=2, shrinkB=0))
    if avec_annee:                                        # grande année en filigrane, comme dans une animation
        ax.text(0.04, 0.06, str(annee), transform=ax.transAxes, fontsize=54, color="#ededed", fontweight="bold", zorder=0)
    titrer(ax, "Richesse et espérance de vie",
           f"Du petit point ({a0}) à la bulle ({annee})\nTaille de la bulle = population")


def fig_preston(d, annee, limites=None, taille=(9.5, 5.8), avec_annee=True):
    fig, ax = plt.subplots(figsize=taille)
    panneau_preston(ax, d, annee, limites, avec_annee)
    return fig


# ------------------------------------------------------------------
# Panneau 4 : Convergence (lineplot)
# ------------------------------------------------------------------
def panneau_convergence(ax, d, mesure="sigma"):
    s = sigma_serie(d)
    col = "sigma" if mesure == "sigma" else "ratio"
    a0, a1 = int(s["annee"].iloc[0]), int(s["annee"].iloc[-1])
    sns.lineplot(data=s, x="annee", y=col, color=ENCRE, linewidth=2.8, marker="o", markersize=5, ax=ax)
    ax.set_ylim(0, s[col].max() * 1.3)
    ax.xaxis.set_major_locator(MaxNLocator(nbins=5, integer=True))
    debut, fin = s[col].iloc[0], s[col].iloc[-1]
    ax.axhline(debut, color=AXE, linestyle=":", linewidth=1.2)
    for annee, v in ((a0, debut), (a1, fin)):
        ax.annotate(f"{v:.2f}" if col == "sigma" else f"× {v:.1f}", xy=(annee, v), xytext=(0, 11), textcoords="offset points",
                    ha="center", fontsize=11, fontweight="bold", color=ENCRE)
    var = (fin / debut - 1) * 100
    ax.text(0.5, 0.06, f"Dispersion {'en baisse' if fin < debut else 'en hausse'} : {var:+.0f} % entre {a0} et {a1}",
            transform=ax.transAxes, ha="center", fontsize=10, color=ENCRE_2)
    ax.set_xlabel("")
    ax.set_ylabel("Écart type de ln(PIB/hab.)" if col == "sigma" else "Plus riche / plus pauvre")
    titrer(ax, "Convergence", "L'écart entre les pays se réduit-il ?\n" +
           ("Dispersion des niveaux de vie" if col == "sigma" else "Rapport entre le PIB/hab. le plus haut et le plus bas") + f" ({d['pays'].nunique()} pays)")


def fig_convergence(d, mesure="sigma", taille=(8, 5)):
    fig, ax = plt.subplots(figsize=taille)
    if d["pays"].nunique() < 3:
        _message(ax, "Sélectionner au moins trois pays pour mesurer une dispersion.")
    else:
        panneau_convergence(ax, d, mesure)
    return fig


# ------------------------------------------------------------------
# Panneau 5 : Rattrapage (regplot)
# ------------------------------------------------------------------
def panneau_rattrapage(ax, d):
    beta, res = calcul_rattrapage(d)
    a0, a1 = int(d["annee"].min()), int(d["annee"].max())
    if res is None:
        _message(ax, "Sélectionner au moins quatre pays pour estimer un rattrapage.")
        return
    pays = _pays_presents(d)
    ax.set_xscale("log")
    sns.regplot(data=beta, x="depart", y="croissance", logx=True, scatter=False, color=ENCRE, ci=95, seed=0,
                line_kws={"linewidth": 2}, ax=ax)
    sns.scatterplot(data=beta, x="depart", y="croissance", hue="pays", hue_order=pays, palette=COULEURS,
                    s=140, edgecolor="white", linewidth=1.2, legend=False, ax=ax, zorder=3)
    for _, l in beta.iterrows():
        ax.annotate(l["pays"], xy=(l["depart"], l["croissance"]), xytext=(8, 6), textcoords="offset points",
                    fontsize=TAILLE_ETIQ, color=ENCRE)
    ax.margins(y=0.18)
    ax.set_xlabel(f"PIB par habitant en {a0} (USD constants, échelle log)\n"
                  f"pente = {res.slope:.2f}  ·  R² = {res.rvalue ** 2:.2f}  ·  p = {res.pvalue:.2f}  ·  n = {len(beta)}")
    ax.set_ylabel("Croissance annuelle moyenne (%)")
    bas, haut = beta["depart"].min(), beta["depart"].max()
    ax.set_xticks([t for t in (250, 500, 1000, 2000, 4000, 8000) if bas * 0.8 <= t <= haut * 1.2])
    ax.xaxis.set_major_formatter(FuncFormatter(fmt_auto))
    ax.xaxis.set_minor_formatter(NullFormatter())
    titrer(ax, "Rattrapage", f"Les plus pauvres croissent-ils plus vite ? ({a0} à {a1})\nDroite et bande à 95 % ({len(beta)} points : indicatif)")


def fig_rattrapage(d, taille=(8, 5.6)):
    fig, ax = plt.subplots(figsize=taille)
    panneau_rattrapage(ax, d)
    return fig


# ------------------------------------------------------------------
# Panneau 6 : Profils (heatmap)
# ------------------------------------------------------------------
def ordre_clustermap(z):
    """Ordre des pays par similarité : on construit un clustermap (figure-level) uniquement pour lire l'ordre."""
    if len(z) < 3:
        return z.index.tolist()
    cg = sns.clustermap(z, method="average", metric="euclidean")
    ordre = cg.data2d.index.tolist()
    plt.close(cg.fig)
    return ordre


def panneau_profils(ax, d, ordre_pays=None):
    moyennes, z = profils(d)
    ordre_pays = ordre_clustermap(z) if ordre_pays is None else ordre_pays
    donnees = z.loc[ordre_pays, INDICATEURS].T
    annot = pd.DataFrame(index=INDICATEURS, columns=ordre_pays, dtype=object)
    for nom in INDICATEURS:
        for p in ordre_pays:
            annot.loc[nom, p] = formater(nom, moyennes.loc[p, nom])
    sns.heatmap(donnees, ax=ax, cmap=CMAP_DIV, center=0, vmin=-2.5, vmax=2.5, annot=annot.values, fmt="",
                annot_kws={"fontsize": 9}, linewidths=1.2, linecolor="white",
                cbar_kws={"orientation": "horizontal", "shrink": 0.75, "pad": 0.16, "aspect": 30,
                          "label": "Écart à la moyenne des pays (en écarts types)"})
    ax.set_yticklabels([ETIQ_COURTES[i] for i in INDICATEURS], rotation=0)
    ax.set_xticklabels(ordre_pays, rotation=40, ha="right")
    for e in ax.get_xticklabels():
        e.set_color(GROUPE_COULEURS[GROUPES[e.get_text()]])
    ax.set_xlabel(""); ax.set_ylabel("")
    position = 0
    for theme, lst in THEMES.items():
        ax.text(1.02, position + len(lst) / 2, theme.upper(), transform=ax.get_yaxis_transform(), rotation=270,
                va="center", ha="left", fontsize=9.5, color=ENCRE_2, fontweight="bold")
        position += len(lst)
        if position < len(INDICATEURS):
            ax.axhline(position, color="white", linewidth=6)
    a1 = int(d["annee"].max())
    titrer(ax, "Profils des pays", f"Moyenne {a1 - 2} à {a1}\nNom en orange brûlé : pays enclavés")


def fig_profils(d):
    n = d["pays"].nunique()
    fig, ax = plt.subplots(figsize=(max(5.2, 0.7 * n + 3.2), 8.2))
    if n < 3:
        _message(ax, "Sélectionner au moins trois pays pour comparer des profils.")
    else:
        panneau_profils(ax, d)
    return fig


# ------------------------------------------------------------------
# Fiche pays
# ------------------------------------------------------------------
def fig_fiche_z(d, pays, taille=(8.5, 6.8)):
    moyennes, z = profils(d)
    fig, ax = plt.subplots(figsize=taille)
    if pays not in z.index or len(z) < 3:
        _message(ax, "Sélectionner au moins trois pays pour situer un pays.")
        return fig
    t = pd.DataFrame({"indic": [ETIQ_COURTES[i] for i in INDICATEURS], "z": [z.loc[pays, i] for i in INDICATEURS]})
    sns.barplot(data=t, y="indic", x="z", order=t["indic"].tolist(), color=GRILLE, errorbar=None, ax=ax)
    for barre, v in zip(ax.patches, t["z"]):              # orange au dessus de la moyenne, bleu gris en dessous
        barre.set_facecolor("#e8710a" if v >= 0 else "#6d93b8")
    ax.bar_label(ax.containers[0], labels=[formater(i, moyennes.loc[pays, i]) for i in INDICATEURS], padding=4, fontsize=9, color=ENCRE)
    ax.axvline(0, color=ENCRE_2, linewidth=1)
    lim = max(2.5, np.abs(t["z"]).max() * 1.35)
    ax.set_xlim(-lim, lim)
    ax.grid(False, axis="y")
    ax.set_xlabel("Écart à la moyenne des pays sélectionnés (en écarts types)")
    ax.set_ylabel("")
    position = 0
    for theme, lst in THEMES.items():
        ax.text(1.01, position + len(lst) / 2 - 0.5, theme.upper(), transform=ax.get_yaxis_transform(), rotation=270,
                va="center", ha="left", fontsize=9, color=ENCRE_2, fontweight="bold")
        position += len(lst)
        if position < len(INDICATEURS):
            ax.axhline(position - 0.5, color="white", linewidth=5)
    a1 = int(d["annee"].max())
    titrer(ax, f"Où se situe {pays} ?", f"Moyenne {a1 - 2} à {a1}. Orange : au dessus de la moyenne, bleu : en dessous\nLa valeur réelle est écrite au bout de chaque barre")
    return fig


def fig_pays_vs_union(d, pays, indicateur, taille=(8.5, 4.6)):
    fig, ax = plt.subplots(figsize=taille)
    a1 = int(d["annee"].max())
    # Bande grise = du pays le plus bas au pays le plus haut (intervalle ("pi", 100)) ; trait gris = moyenne des pays
    sns.lineplot(data=d, x="annee", y=indicateur, errorbar=("pi", 100), color="#9a9a9a", linewidth=2, linestyle="--",
                 err_kws={"alpha": 0.18}, ax=ax)
    dp = d[d["pays"] == pays]
    sns.lineplot(data=dp, x="annee", y=indicateur, color=COULEURS[pays], linewidth=3.2, marker="o", markersize=5, ax=ax)
    ax.xaxis.set_major_locator(MaxNLocator(nbins=8, integer=True))
    ax.yaxis.set_major_formatter(FuncFormatter(fmt_auto))
    ax.set_xlabel(""); ax.set_ylabel("")
    ax.annotate(pays, xy=(a1, dp[dp["annee"] == a1][indicateur].iloc[0]), xytext=(6, 0), textcoords="offset points",
                va="center", fontsize=TAILLE_ETIQ + 1, fontweight="bold", color=COULEURS[pays])
    ax.annotate("moyenne", xy=(a1, d[d["annee"] == a1][indicateur].mean()), xytext=(6, 0), textcoords="offset points",
                va="center", fontsize=TAILLE_ETIQ, color="#7a7a7a")
    ax.margins(x=0.12)
    titrer(ax, ETIQUETTES[indicateur], "Trait gris : moyenne simple des pays. Bande grise : du pays le plus bas au pays le plus haut")
    return fig


# ------------------------------------------------------------------
# Affiche UEMOA 360 (même mise en page que dans le notebook)
# ------------------------------------------------------------------
def bandeau(ax, base):
    k = kpi_union(base)
    ax.axis("off"); ax.set_xlim(0, 4); ax.set_ylim(0, 1)
    a0 = k["a0"]
    tuiles = [
        ("Population de l'Union", f"{k['pop1'] / 1e6:.0f} millions", f"{(k['pop1'] / k['pop0'] - 1) * 100:+.0f} % depuis {a0}"),
        ("PIB par habitant (pondéré)", f"{k['pib1']:,.0f} USD".replace(",", " "), f"{(k['pib1'] / k['pib0'] - 1) * 100:+.0f} % depuis {a0}"),
        ("Espérance de vie (pondérée)", f"{k['vie1']:.1f} ans", f"{k['vie1'] - k['vie0']:+.1f} an(s) depuis {a0}"),
        ("Écart plus riche / plus pauvre", f"× {k['ratio1']:.1f}", f"contre × {k['ratio0']:.1f} en {a0}"),
    ]
    for i, (lib, val, det) in enumerate(tuiles):
        ax.plot([i + 0.01, i + 0.01], [0.06, 0.94], color=ORANGE, linewidth=4, solid_capstyle="butt")
        ax.text(i + 0.06, 0.97, lib, fontsize=11, color=ENCRE_2, va="top")
        ax.text(i + 0.06, 0.50, val, fontsize=24, fontweight="bold", color=ENCRE, va="center")
        ax.text(i + 0.06, 0.03, det, fontsize=10.5, color=ENCRE_2, va="bottom")


def construire_affiche(base):
    a0, a1 = int(base["annee"].min()), int(base["annee"].max())
    with plt.rc_context({"font.size": 11, "xtick.labelsize": 11, "ytick.labelsize": 11, "axes.labelsize": 11.5}):
        fig = plt.figure(figsize=(20, 12.5))
        haut = fig.add_gridspec(3, 1, height_ratios=[1.0, 0.95, 8.0], hspace=0, left=0.045, right=0.975, top=0.895, bottom=0.10)
        bandeau(fig.add_subplot(haut[0]), base)
        corps = haut[2].subgridspec(1, 2, width_ratios=[3.0, 1.15], wspace=0.30)
        gauche = corps[0].subgridspec(2, 3, wspace=0.5, hspace=0.42)
        panneau_trajectoires(fig.add_subplot(gauche[0, 0:2]), base, "pib_hab", union=False)
        panneau_classement(fig.add_subplot(gauche[0, 2]), base, "pib_hab", a1, None)
        panneau_preston(fig.add_subplot(gauche[1, 0]), base, a1)
        panneau_convergence(fig.add_subplot(gauche[1, 1]), base)
        panneau_rattrapage(fig.add_subplot(gauche[1, 2]), base)
        panneau_profils(fig.add_subplot(corps[1]), base)
        fig.add_artist(Rectangle((0.012, 0.928), 0.007, 0.05, transform=fig.transFigure, color=ORANGE))
        fig.text(0.03, 0.962, "UEMOA 360", fontsize=30, fontweight="bold", color=ENCRE, va="center")
        fig.text(0.03, 0.932, f"Huit économies, une trajectoire ? Tableau de bord statistique, {a0} à {a1}", fontsize=13, color=ENCRE_2, va="center")
        fig.text(0.045, 0.025, "Source : Banque mondiale, World Development Indicators. Profils : moyenne "
                 f"{a1 - 2} à {a1}, écart à la moyenne des huit pays en écarts types. Convergence : écart type du logarithme du PIB par habitant. "
                 "Réalisé avec Seaborn.", fontsize=9.5, color=ENCRE_2)
    return fig

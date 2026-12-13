"""
rapport.py : fabrique le RAPPORT HTML autonome (figures intégrées en base64) que l'on peut ouvrir dans un navigateur,
imprimer ou enregistrer en PDF depuis le navigateur (Ctrl + P).
"""
import base64
import datetime
import html
import os
import re

import analyses as A
import donnees as D
import graphiques as G

APP_DIR = os.path.dirname(os.path.abspath(__file__))
MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]


def _b64(octets):
    return base64.b64encode(octets).decode("ascii")


def _md(texte):
    """Mini conversion Markdown : **gras** seulement, après échappement HTML."""
    return re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", html.escape(texte))


def _liste(items):
    return "<ul>" + "".join(f"<li>{_md(i)}</li>" for i in items) + "</ul>"


def _bloc(titre, png, lecture, commentaire):
    corps = f"<section><h2>{html.escape(titre)}</h2>"
    corps += f'<img src="data:image/png;base64,{_b64(png)}" alt="{html.escape(titre)}">'
    corps += f'<div class="lecture"><h3>Lecture automatique</h3>{_liste(lecture)}</div>'
    if commentaire and commentaire.strip():
        paras = "".join(f"<p>{html.escape(p)}</p>" for p in commentaire.strip().split("\n") if p.strip())
        corps += f'<div class="analyse"><h3>Analyse</h3>{paras}</div>'
    return corps + "</section>"


CSS = """
body{font-family:'Times New Roman',serif;color:#191919;max-width:980px;margin:0 auto;padding:32px 24px;line-height:1.5}
header{border-left:8px solid #e8710a;padding-left:16px;margin-bottom:28px;display:flex;justify-content:space-between;align-items:center;gap:16px}
header h1{margin:0;font-size:30px} header p{margin:4px 0 0;color:#666}
header img{height:84px}
h2{color:#c25e00;border-bottom:2px solid #fdf1e6;padding-bottom:4px;margin-top:34px}
h3{margin:10px 0 4px;font-size:15px;color:#c25e00}
img{max-width:100%;display:block;margin:10px auto}
.kpi{display:flex;gap:12px;flex-wrap:wrap}
.kpi div{flex:1 1 200px;border-left:5px solid #e8710a;background:#fdf1e6;padding:8px 12px}
.kpi b{display:block;font-size:22px}
.lecture{background:#fdf1e6;border-left:5px solid #e8710a;padding:6px 14px;margin:8px 0}
.analyse{border:1px solid #e8710a;padding:6px 14px;margin:8px 0}
footer{margin-top:40px;font-size:12px;color:#666;border-top:1px solid #ddd;padding-top:8px}
section{page-break-inside:avoid}
@media print{body{max-width:none}}
"""


def construire_rapport(titre, auteurs, vues, d, base, params, commentaires):
    """vues : liste parmi trajectoires, classement, preston, convergence, rattrapage, profils, pays.
    params : indicateur, mode, annee, annee_ref, pays_fiche ..."""
    a0, a1 = int(d["annee"].min()), int(d["annee"].max())
    aujourd = datetime.date.today()
    date_txt = f"{aujourd.day} {MOIS[aujourd.month - 1]} {aujourd.year}"
    with open(os.path.join(APP_DIR, "assets", "logo_ise.png"), "rb") as f:
        logo = _b64(f.read())
    pays_txt = A.liste(sorted(d["pays"].unique(), key=D.ORDRE_PAYS.index))
    k = D.kpi_union(d)
    kp = (f'<div class="kpi"><div>Population<b>{k["pop1"] / 1e6:.0f} millions</b>en {a1}</div>'
          f'<div>PIB par habitant (pondéré)<b>{A.fr(k["pib1"], 0)} USD</b>{A.fr((k["pib1"] / k["pib0"] - 1) * 100, 0, True)} % depuis {a0}</div>'
          f'<div>Espérance de vie (pondérée)<b>{A.fr(k["vie1"], 1)} ans</b>{A.fr(k["vie1"] - k["vie0"], 1, True)} an(s) depuis {a0}</div>'
          f'<div>Écart plus riche / plus pauvre<b>× {A.fr(k["ratio1"], 1)}</b>contre × {A.fr(k["ratio0"], 1)} en {a0}</div></div>')

    ind = params["indicateur"]
    blocs = []
    if "trajectoires" in vues:
        png = G.en_png(G.fig_trajectoires(d, ind, params.get("mode", "niveau")), 150)
        blocs.append(_bloc(f"Trajectoires : {D.ETIQUETTES[ind]}", png, A.lecture_trajectoires(d, ind, params.get("mode", "niveau")), commentaires.get("trajectoires")))
    if "classement" in vues:
        png = G.en_png(G.fig_classement(d, ind, a1, a0), 150)
        blocs.append(_bloc(f"Classement en {a1} : {D.ETIQUETTES[ind]}", png, A.lecture_classement(d, ind, a1, a0), commentaires.get("classement")))
    if "preston" in vues:
        png = G.en_png(G.fig_preston(d, a1), 150)
        blocs.append(_bloc("Richesse et espérance de vie", png, A.lecture_preston(d, a1), commentaires.get("preston")))
    if "convergence" in vues and d["pays"].nunique() >= 3:
        png = G.en_png(G.fig_convergence(d), 150)
        blocs.append(_bloc("Convergence", png, A.lecture_convergence(d), commentaires.get("convergence")))
    if "rattrapage" in vues and d["pays"].nunique() >= 4:
        png = G.en_png(G.fig_rattrapage(d), 150)
        blocs.append(_bloc("Rattrapage", png, A.lecture_rattrapage(d), commentaires.get("rattrapage")))
    if "profils" in vues and d["pays"].nunique() >= 3:
        png = G.en_png(G.fig_profils(d), 150)
        blocs.append(_bloc("Profils des pays", png, A.lecture_profils(d), commentaires.get("profils")))
    if "pays" in vues and params.get("pays_fiche") in set(d["pays"]) and d["pays"].nunique() >= 3:
        p = params["pays_fiche"]
        png = G.en_png(G.fig_fiche_z(d, p), 150)
        blocs.append(_bloc(f"Fiche pays : {p}", png, A.lecture_pays(d, p), commentaires.get(f"pays_{p}")))

    return f"""<!doctype html><html lang="fr"><head><meta charset="utf-8"><title>{html.escape(titre)}</title>
<style>{CSS}</style></head><body>
<header><div><h1>{html.escape(titre)}</h1><p>{html.escape(auteurs)} · {date_txt}</p>
<p>Pays : {html.escape(pays_txt)} · Période : {a0} à {a1}</p></div><img src="data:image/png;base64,{logo}" alt="ISE ENEAM"></header>
<h2>Chiffres clés</h2>{kp}
{''.join(blocs)}
<footer>Source : Banque mondiale, World Development Indicators. Les lectures automatiques sont des constats descriptifs calculés
sur les données affichées : elles ne constituent ni des prévisions ni des relations de cause à effet. Moyennes simples sauf mention
contraire. Graphiques réalisés avec Seaborn. Les derniers millésimes des données peuvent être des estimations.</footer>
</body></html>"""

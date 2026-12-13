"""
UEMOA 360 : application de tableau de bord (Streamlit) construite sur les graphiques Seaborn du projet.
Lancement :  streamlit run app.py   (ou double clic sur lancer_dashboard.bat)
"""
import base64
import inspect
import json
import os
import time

import pandas as pd
import streamlit as st
from PIL import Image

import analyses as A
import donnees as D
import graphiques as G
import rapport as R
try:
    import interactif as I                     # bonus Plotly : facultatif
except ImportError:
    I = None

APP_DIR = os.path.dirname(os.path.abspath(__file__))
FICHIER_BASE = "base_uemoa_2002_2023.csv"
FICHIER_COMMENTAIRES = os.path.join(APP_DIR, "commentaires_uemoa360.json")
PAGES = ["Accueil", "Tableau de bord", "Fiches pays", "Rapport et exports", "Méthode et données"]

st.set_page_config(page_title="UEMOA 360", page_icon=Image.open(os.path.join(APP_DIR, "assets", "logo_ise.png")),
                   layout="wide", initial_sidebar_state="expanded")


# ======================================================================
# 1. Outils : images, styles, mémoire des commentaires
# ======================================================================
def b64_fichier(chemin):
    with open(chemin, "rb") as f:
        return base64.b64encode(f.read()).decode("ascii")


LOGO_B64 = b64_fichier(os.path.join(APP_DIR, "assets", "logo_ise.png"))
FILIGRANE_B64 = b64_fichier(os.path.join(APP_DIR, "assets", "logo_ise_filigrane.png"))


def injecter_style(page_accueil):
    """CSS de l'application : filigrane du logo ISE, cartes, bandeau d'accueil."""
    masque = ('[data-testid="stSidebar"],[data-testid="stSidebarCollapsedControl"],[data-testid="collapsedControl"]{display:none !important}'
              if page_accueil else "")
    st.markdown(f"""<style>
    .stApp::before{{content:"";position:fixed;inset:0;z-index:0;pointer-events:none;opacity:.09;
        background:url(data:image/png;base64,{FILIGRANE_B64}) center 58% / min(66vmin,640px) no-repeat;}}
    [data-testid="stSidebar"]{{background:#fdf1e6}}
    .block-container{{padding-top:3.6rem;max-width:1400px}}
    .hero{{display:flex;align-items:center;gap:28px;padding:26px 30px;border-radius:16px;
        background:linear-gradient(120deg,#fff 0%,#fdf1e6 60%,#fbd9b8 100%);border:1px solid #f4cfa8}}
    .hero img{{height:150px;border-radius:8px;background:#fff}}
    .hero .sur{{font-size:.85rem;letter-spacing:.12em;text-transform:uppercase;color:#c25e00;font-weight:700}}
    .hero h1{{font-size:3.4rem;margin:.1rem 0;line-height:1;color:#191919}}
    .hero p{{font-size:1.12rem;color:#444;margin:.4rem 0 0;max-width:760px}}
    .kpi{{border-left:6px solid #e8710a;background:#fff;padding:10px 14px;border-radius:0 10px 10px 0;box-shadow:0 1px 4px #0001}}
    .kpi small{{color:#666}} .kpi b{{display:block;font-size:1.7rem;color:#191919}} .kpi span{{color:#c25e00;font-size:.9rem}}
    .carte{{border:1px solid #f1d5bb;border-radius:12px;padding:14px 16px;background:#ffffffee;height:100%;min-height:130px}}
    .carte h4{{margin:0 0 6px;color:#c25e00}} .carte p{{margin:0;color:#333;font-size:.95rem}}
    .etape{{display:inline-block;background:#e8710a;color:#fff;border-radius:50%;width:26px;height:26px;text-align:center;font-weight:700;margin-right:8px}}
    .note{{font-size:.85rem;color:#666}}
    {masque}
    </style>""", unsafe_allow_html=True)


def afficher_image(png, conteneur=st):
    """Affiche une image PNG sur toute la largeur (compatible avec plusieurs versions de Streamlit)."""
    try:
        conteneur.image(png, width="stretch")
    except Exception:
        conteneur.image(png, use_container_width=True)


def charger_commentaires():
    try:
        with open(FICHIER_COMMENTAIRES, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def sauver_commentaire(vue):
    """Appelée quand l'utilisateur modifie une zone de texte : on mémorise et on enregistre dans un fichier."""
    st.session_state["commentaires"][vue] = st.session_state[f"zone_{vue}"]
    try:
        with open(FICHIER_COMMENTAIRES, "w", encoding="utf-8") as f:
            json.dump(st.session_state["commentaires"], f, ensure_ascii=False, indent=1)
    except Exception:
        pass                                          # enregistrement impossible : les commentaires restent en mémoire


def aller(page):
    st.session_state["nav"] = page


def lecture_et_notes(vue, lecture, colonne=None):
    """Colonne de droite : lecture automatique + zone d'analyse personnelle de l'utilisateur."""
    cible = colonne if colonne is not None else st
    with cible.container(border=True):
        st.markdown("**Lecture automatique**")
        st.markdown("\n".join(f"- {phrase}" for phrase in lecture))
    cible.markdown("**Votre analyse** (enregistrée automatiquement)")
    cible.text_area("Votre analyse", value=st.session_state["commentaires"].get(vue, ""), key=f"zone_{vue}", height=170,
                    placeholder="Écrivez ici votre interprétation de ce graphique. Elle sera reprise dans le rapport.",
                    label_visibility="collapsed", on_change=sauver_commentaire, args=(vue,))


def sous_le_capot(*fonctions):
    """Montre le vrai code Seaborn qui a dessiné le graphique (lu directement dans graphiques.py)."""
    with st.expander("Sous le capot : le code Seaborn de ce graphique"):
        for f in fonctions:
            st.code(inspect.getsource(f), language="python")


# ======================================================================
# 2. Données
# ======================================================================
def trouver_base():
    for dossier in (APP_DIR, os.path.join(APP_DIR, "data"), os.getcwd()):
        chemin = os.path.join(dossier, FICHIER_BASE)
        if os.path.exists(chemin):
            return chemin
    return None


@st.cache_data(show_spinner=False)
def lire_cache(chemin, horodatage):
    return D.lire_base(chemin)


def obtenir_base():
    chemin = trouver_base()
    if chemin:
        try:
            return lire_cache(chemin, os.path.getmtime(chemin))
        except ValueError as e:
            st.error(f"La base trouvée n'est pas valide : {e}")
            st.stop()
    st.warning(f"Le fichier **{FICHIER_BASE}** est introuvable. Placez-le dans le dossier de l'application "
               "(à côté de app.py), ou téléversez-le ci-dessous.")
    fichier = st.file_uploader("Base UEMOA (CSV)", type="csv")
    if fichier is None:
        st.stop()
    try:
        return D.lire_base(fichier)
    except ValueError as e:
        st.error(f"Base non valide : {e}")
        st.stop()


# ======================================================================
# 3. Barre latérale : navigation et filtres
# ======================================================================
def barre_laterale(base):
    a_min, a_max = int(base["annee"].min()), int(base["annee"].max())
    with st.sidebar:
        st.markdown(f'<img src="data:image/png;base64,{LOGO_B64}" style="width:120px;border-radius:8px;background:#fff">', unsafe_allow_html=True)
        st.markdown("### UEMOA 360")
        page = st.radio("Navigation", PAGES, index=PAGES.index(st.session_state["nav"]), key="nav_radio",
                        on_change=lambda: aller(st.session_state["nav_radio"]))
        st.divider()
        st.markdown("#### Filtres")
        c1, c2, c3 = st.columns(3)
        # Raccourcis de sélection (les boutons modifient la liste des pays choisis)
        c1.button("Tous", on_click=lambda: st.session_state.update(f_pays=list(D.ORDRE_PAYS)), key="b_tous")
        c2.button("Côtiers", on_click=lambda: st.session_state.update(f_pays=[p for p in D.ORDRE_PAYS if D.GROUPES[p] == "Côtier"]), key="b_cot")
        c3.button("Enclavés", on_click=lambda: st.session_state.update(f_pays=[p for p in D.ORDRE_PAYS if D.GROUPES[p] == "Enclavé"]), key="b_enc")
        st.session_state.setdefault("f_pays", list(D.ORDRE_PAYS))
        pays = st.multiselect("Pays", D.ORDRE_PAYS, key="f_pays")
        periode = st.slider("Période", a_min, a_max, (a_min, a_max), key="f_periode")
        st.caption("Les filtres s'appliquent à tout le tableau de bord, aux fiches pays et au rapport.")
    return page, pays, periode


# ======================================================================
# 4. Pages
# ======================================================================
def page_accueil(base):
    k = D.kpi_union(base)
    a0, a1 = k["a0"], k["a1"]
    st.markdown(f"""<div class="hero"><img src="data:image/png;base64,{LOGO_B64}">
        <div><div class="sur">ISE · ENEAM · Projet du Groupe 2</div><h1>UEMOA 360</h1>
        <p>Le tableau de bord statistique des huit économies de l'Union économique et monétaire ouest africaine, de {a0} à {a1} :
        quinze indicateurs, des graphiques interactifs et une lecture commentée de chacun.</p>
        <p><b>Question directrice :</b> les huit économies se rapprochent-elles, et quels profils se dégagent ?</p></div></div>""",
                unsafe_allow_html=True)
    st.write("")
    c = st.columns(4)
    tuiles = [("Population de l'Union", f"{k['pop1'] / 1e6:.0f} millions", f"{A.fr((k['pop1'] / k['pop0'] - 1) * 100, 0, True)} % depuis {a0}"),
              ("PIB par habitant (pondéré)", f"{A.fr(k['pib1'], 0)} USD", f"{A.fr((k['pib1'] / k['pib0'] - 1) * 100, 0, True)} % depuis {a0}"),
              ("Espérance de vie (pondérée)", f"{A.fr(k['vie1'], 1)} ans", f"{A.fr(k['vie1'] - k['vie0'], 1, True)} an(s) depuis {a0}"),
              ("Écart plus riche / plus pauvre", f"× {A.fr(k['ratio1'], 1)}", f"contre × {A.fr(k['ratio0'], 1)} en {a0}")]
    for col, (lib, val, det) in zip(c, tuiles):
        col.markdown(f'<div class="kpi"><small>{lib}</small><b>{val}</b><span>{det}</span></div>', unsafe_allow_html=True)
    st.write("")
    st.markdown("### Ce que vous pouvez faire")
    cartes = [("Suivre 15 indicateurs", "Trajectoires en niveau, en indice base 100 ou en écart à la moyenne, avec lissage des séries volatiles."),
              ("Classer et comparer", "Classement d'une année au choix, avec les places gagnées ou perdues depuis le début de la période."),
              ("Voir la richesse et la santé", "Courbe de Preston animée année par année : des bulles proportionnelles à la population."),
              ("Mesurer la convergence", "Dispersion des niveaux de vie et test de rattrapage : les économies se rapprochent-elles ?"),
              ("Lire les profils", "Carte de chaleur des quinze indicateurs, pays regroupés par similarité, et une fiche pour chaque pays."),
              ("Produire un rapport", "Un rapport HTML prêt à imprimer, l'affiche UEMOA 360 et vos commentaires, en un clic.")]
    for rang in (cartes[:3], cartes[3:]):
        cols = st.columns(3)
        for col, (t, txt) in zip(cols, rang):
            col.markdown(f'<div class="carte"><h4>{t}</h4><p>{txt}</p></div>', unsafe_allow_html=True)
        st.write("")
    st.markdown("### Comment ça marche")
    st.markdown('<span class="etape">1</span>Choisissez pays et période dans les filtres &nbsp; '
                '<span class="etape">2</span>Explorez les six vues &nbsp; '
                '<span class="etape">3</span>Lisez le commentaire automatique &nbsp; '
                '<span class="etape">4</span>Ajoutez votre analyse &nbsp; '
                '<span class="etape">5</span>Exportez le rapport', unsafe_allow_html=True)
    st.write("")
    b1, b2, b3, _ = st.columns([2, 1.3, 1.5, 3])
    b1.button("Explorer le tableau de bord  →", type="primary", on_click=aller, args=("Tableau de bord",), key="go_dash")
    b2.button("Fiches pays", on_click=aller, args=("Fiches pays",), key="go_pays")
    b3.button("Méthode et données", on_click=aller, args=("Méthode et données",), key="go_meth")
    st.markdown(f'<p class="note">Source : Banque mondiale, World Development Indicators. {len(base)} observations, '
                f'{base["pays"].nunique()} pays, {a0} à {a1}. Les lectures automatiques sont des constats descriptifs, '
                'pas des prévisions. Tous les graphiques sont dessinés avec Seaborn.</p>', unsafe_allow_html=True)


def entete(titre, sous_titre=""):
    c1, c2 = st.columns([1, 9])
    c1.button("← Accueil", on_click=aller, args=("Accueil",), key=f"home_{titre}")
    c2.markdown(f"## {titre}")
    if sous_titre:
        st.caption(sous_titre)


def bandeau_kpi(d):
    k = D.kpi_union(d)
    a0, a1 = k["a0"], k["a1"]
    c = st.columns(4)
    c[0].metric("Population", f"{k['pop1'] / 1e6:.0f} M", f"{A.fr((k['pop1'] / k['pop0'] - 1) * 100, 0, True)} % depuis {a0}")
    c[1].metric("PIB/hab. (pondéré)", f"{A.fr(k['pib1'], 0)} USD", f"{A.fr((k['pib1'] / k['pib0'] - 1) * 100, 0, True)} % depuis {a0}")
    c[2].metric("Espérance de vie", f"{A.fr(k['vie1'], 1)} ans", f"{A.fr(k['vie1'] - k['vie0'], 1, True)} an(s)")
    c[3].metric("Écart riche / pauvre", f"× {A.fr(k['ratio1'], 1)}", f"{A.fr(k['ratio1'] - k['ratio0'], 1, True)} vs {a0}", delta_color="inverse")


def page_dashboard(d):
    entete("Tableau de bord", f"{d['pays'].nunique()} pays · {int(d['annee'].min())} à {int(d['annee'].max())}")
    bandeau_kpi(d)
    a0, a1 = int(d["annee"].min()), int(d["annee"].max())
    onglets = st.tabs(["Trajectoires", "Classement", "Richesse et santé", "Convergence", "Rattrapage", "Profils", "Interactif (Plotly)"])

    # ---- Trajectoires
    with onglets[0]:
        gauche, droite = st.columns([1.8, 1])
        with gauche:
            r1, r2 = st.columns([2, 2])
            ind = r1.selectbox("Indicateur", D.INDICATEURS, format_func=D.ETIQUETTES.get, key="t_ind")
            modes = {"niveau": "Niveau", "indice": f"Indice base 100", "ecart": "Écart à la moyenne"}
            if ind in D.NON_INDEXABLES:
                modes.pop("indice")
            mode = r2.radio("Lecture", list(modes), format_func=modes.get, horizontal=True, key="t_mode")
            o1, o2 = st.columns(2)
            lissage = o1.checkbox("Lissage sur 3 ans", value=False, key="t_liss", disabled=ind not in D.VOLATILS,
                                  help="Disponible pour les indicateurs très volatils (croissance, inflation, IDE).")
            union = o2.checkbox("Montrer la moyenne", value=True, key="t_union")
            png = G.en_png(G.fig_trajectoires(d, ind, mode, lissage, union), 170)
            afficher_image(png)
            st.download_button("Télécharger l'image (PNG)", png, f"trajectoires_{ind}.png", "image/png", key="dl_t")
        lecture_et_notes("trajectoires", A.lecture_trajectoires(d, ind, mode), droite)
        with st.expander("Voir les valeurs (tableau)"):
            st.dataframe(d.pivot(index="annee", columns="pays", values=ind), width="stretch")
        sous_le_capot(G.panneau_trajectoires)

    # ---- Classement
    with onglets[1]:
        gauche, droite = st.columns([1.5, 1])
        with gauche:
            r1, r2 = st.columns(2)
            ind = r1.selectbox("Indicateur", D.INDICATEURS, format_func=D.ETIQUETTES.get, key="c_ind")
            annee = r2.slider("Année", a0, a1, a1, key="c_annee")
            avec_ref = st.checkbox(f"Montrer les places gagnées ou perdues depuis {a0}", value=True, key="c_ref") and annee > a0
            png = G.en_png(G.fig_classement(d, ind, annee, a0 if avec_ref else None), 170)
            afficher_image(png)
            st.download_button("Télécharger l'image (PNG)", png, f"classement_{ind}_{annee}.png", "image/png", key="dl_c")
        lecture_et_notes("classement", A.lecture_classement(d, ind, annee, a0), droite)
        sous_le_capot(G.panneau_classement)

    # ---- Preston
    with onglets[2]:
        gauche, droite = st.columns([1.8, 1])
        with gauche:
            annee = st.slider("Année", a0, a1, a1, key="p_annee")
            lim = (d["pib_hab"].min(), d["pib_hab"].max(), d["esperance_vie"].min(), d["esperance_vie"].max(),
                   d["population"].min(), d["population"].max())
            lancer = st.button("▶ Lancer l'animation", key="p_anim", help="Fait défiler les années une à une.")
            emplacement = st.empty()
            if lancer:
                for a in range(a0, a1 + 1):          # une image par année, mêmes limites d'axes pour que rien ne saute
                    afficher_image(G.en_png(G.fig_preston(d, a, lim), 110), emplacement)
                    time.sleep(0.12)
            else:
                png = G.en_png(G.fig_preston(d, annee, lim), 170)
                afficher_image(png, emplacement)
                st.download_button("Télécharger l'image (PNG)", png, f"preston_{annee}.png", "image/png", key="dl_p")
        lecture_et_notes("preston", A.lecture_preston(d, annee), droite)
        sous_le_capot(G.panneau_preston)

    # ---- Convergence
    with onglets[3]:
        gauche, droite = st.columns([1.5, 1])
        with gauche:
            mesure = st.radio("Mesure", ["sigma", "ratio"], horizontal=True, key="v_mes",
                              format_func={"sigma": "Dispersion (écart type de ln PIB/hab.)", "ratio": "Rapport plus riche / plus pauvre"}.get)
            png = G.en_png(G.fig_convergence(d, mesure), 170)
            afficher_image(png)
            st.download_button("Télécharger l'image (PNG)", png, "convergence.png", "image/png", key="dl_v")
        lecture_et_notes("convergence", A.lecture_convergence(d) if d["pays"].nunique() >= 3 else ["Sélectionner au moins trois pays."], droite)
        with st.expander("Voir les valeurs (tableau)"):
            st.dataframe(A.sigma_serie(d).rename(columns={"annee": "Année", "sigma": "Écart type de ln(PIB/hab.)", "ratio": "Plus riche / plus pauvre"}), width="stretch", hide_index=True)
        sous_le_capot(G.panneau_convergence)

    # ---- Rattrapage
    with onglets[4]:
        gauche, droite = st.columns([1.5, 1])
        with gauche:
            png = G.en_png(G.fig_rattrapage(d), 170)
            afficher_image(png)
            st.download_button("Télécharger l'image (PNG)", png, "rattrapage.png", "image/png", key="dl_r")
        lecture_et_notes("rattrapage", A.lecture_rattrapage(d), droite)
        sous_le_capot(G.panneau_rattrapage)

    # ---- Profils
    with onglets[5]:
        gauche, droite = st.columns([1.6, 1])
        with gauche:
            png = G.en_png(G.fig_profils(d), 170)
            afficher_image(png)
            st.download_button("Télécharger l'image (PNG)", png, "profils.png", "image/png", key="dl_pr")
        lecture_et_notes("profils", A.lecture_profils(d), droite)
        sous_le_capot(G.panneau_profils, G.ordre_clustermap)

    # ---- Bonus : graphiques interactifs Plotly
    with onglets[6]:
        onglet_interactif(d)


def afficher_plotly(fig):
    try:
        st.plotly_chart(fig, width="stretch")
    except Exception:
        st.plotly_chart(fig, use_container_width=True)


def onglet_interactif(d):
    st.info("Bonus au delà de Seaborn : cet onglet utilise **Plotly**. Seaborn produit des images (idéal pour publier), "
            "Plotly produit des graphiques qui réagissent à la souris : infobulle au survol, zoom, animation. "
            "Les couleurs et les pays sont les mêmes que dans le reste de l'application.")
    if I is None:
        st.warning("Plotly n'est pas installé. Dans Anaconda Prompt : `pip install plotly`, puis relancer l'application.")
        return
    mode = st.radio("Graphique", ["bulles", "lignes"], horizontal=True, key="i_mode",
                    format_func={"bulles": "Bulles animées (explorateur)", "lignes": "Courbes avec infobulle"}.get)
    if mode == "bulles":
        c1, c2, c3 = st.columns([2, 2, 1])
        x = c1.selectbox("Axe horizontal", D.INDICATEURS, index=0, format_func=D.ETIQUETTES.get, key="i_x")
        y = c2.selectbox("Axe vertical", D.INDICATEURS, index=D.INDICATEURS.index("esperance_vie"), format_func=D.ETIQUETTES.get, key="i_y")
        log_x = c3.checkbox("Échelle log en x", value=True, key="i_log")
        afficher_plotly(I.fig_bulles(d, x, y, log_x))
        st.caption("Taille de la bulle = population. Changez les deux axes pour explorer n'importe quelle relation entre indicateurs.")
        lecture = A.lecture_preston(d, int(d["annee"].max())) if (x, y) == ("pib_hab", "esperance_vie") else \
            ["Choisissez PIB par habitant en abscisse et espérance de vie en ordonnée pour retrouver la courbe de Preston commentée ; "
             "pour les autres couples, la lecture se fait sur le graphique et l'infobulle."]
        cle = "interactif_bulles"
    else:
        ind = st.selectbox("Indicateur", D.INDICATEURS, format_func=D.ETIQUETTES.get, key="i_ind")
        afficher_plotly(I.fig_lignes(d, ind))
        st.caption("Cliquez sur un pays dans la légende pour le masquer, double-cliquez pour l'isoler.")
        lecture = A.lecture_trajectoires(d, ind, "niveau")
        cle = "interactif_lignes"
    lecture_et_notes(cle, lecture)


def page_pays(d):
    entete("Fiches pays", "Où se situe un pays par rapport aux autres pays sélectionnés ?")
    if d["pays"].nunique() < 3:
        st.warning("Sélectionnez au moins trois pays dans les filtres pour obtenir une fiche.")
        return
    liste = [p for p in D.ORDRE_PAYS if p in set(d["pays"])]
    pays = st.selectbox("Pays", liste, key="fp_pays")
    f = A.fiche_pays(d, pays)
    a0, a1 = int(d["annee"].min()), int(d["annee"].max())
    dp = d[d["pays"] == pays].set_index("annee")
    c = st.columns(4)
    c[0].metric("Population", f"{dp.loc[a1, 'population'] / 1e6:.1f} M")
    c[1].metric("PIB par habitant", f"{A.fr(dp.loc[a1, 'pib_hab'], 0)} USD", f"{A.fr((dp.loc[a1, 'pib_hab'] / dp.loc[a0, 'pib_hab'] - 1) * 100, 0, True)} % depuis {a0}")
    c[2].metric("Espérance de vie", f"{A.fr(dp.loc[a1, 'esperance_vie'], 1)} ans", f"{A.fr(dp.loc[a1, 'esperance_vie'] - dp.loc[a0, 'esperance_vie'], 1, True)} an(s)")
    c[3].metric("Position relative", f"{f['rang_score']} sur {f['n']}", f"{A.fr(f['score'], 2, True)} écarts types")
    gauche, droite = st.columns([1.4, 1])
    with gauche:
        png = G.en_png(G.fig_fiche_z(d, pays), 170)
        afficher_image(png)
        st.download_button("Télécharger l'image (PNG)", png, f"fiche_{pays}.png", "image/png", key="dl_fp")
    lecture_et_notes(f"pays_{pays}", A.lecture_pays(d, pays), droite)
    st.markdown("#### Évolution comparée à la moyenne des pays")
    ind = st.selectbox("Indicateur", D.INDICATEURS, format_func=D.ETIQUETTES.get, key="fp_ind")
    afficher_image(G.en_png(G.fig_pays_vs_union(d, pays, ind), 150))
    with st.expander("Tableau des quinze indicateurs"):
        st.dataframe(f["tableau"].drop(columns="_ind"), width="stretch", hide_index=True)
    sous_le_capot(G.fig_fiche_z, G.fig_pays_vs_union)


def page_rapport(d, base):
    entete("Rapport et exports", "Rassemblez graphiques, lectures automatiques et vos commentaires dans un document.")
    st.markdown("#### Rapport HTML")
    titre = st.text_input("Titre", "UEMOA 360 : huit économies, une trajectoire ?", key="r_titre")
    auteurs = st.text_input("Auteurs", "Groupe 2, ISE ENEAM", key="r_aut")
    noms = {"trajectoires": "Trajectoires", "classement": "Classement", "preston": "Richesse et santé", "convergence": "Convergence",
            "rattrapage": "Rattrapage", "profils": "Profils", "pays": "Fiche pays"}
    vues = st.multiselect("Sections à inclure", list(noms), default=list(noms)[:6], format_func=noms.get, key="r_vues")
    c1, c2 = st.columns(2)
    ind = c1.selectbox("Indicateur pour trajectoires et classement", D.INDICATEURS, format_func=D.ETIQUETTES.get, key="r_ind")
    liste = [p for p in D.ORDRE_PAYS if p in set(d["pays"])]
    pays = c2.selectbox("Pays de la fiche", liste, key="r_pays")
    if st.button("Générer le rapport", type="primary", key="r_go"):
        with st.spinner("Construction du rapport..."):
            html = R.construire_rapport(titre, auteurs, vues, d, base, {"indicateur": ind, "pays_fiche": pays}, st.session_state["commentaires"])
        st.session_state["rapport_html"] = html.encode("utf-8")
    if "rapport_html" in st.session_state:
        st.success("Rapport prêt. Ouvrez-le dans votre navigateur ; pour obtenir un PDF, faites Ctrl + P puis « Enregistrer au format PDF ».")
        st.download_button("Télécharger le rapport (HTML)", st.session_state["rapport_html"], "rapport_uemoa360.html", "text/html", key="dl_rap")
    st.divider()
    st.markdown("#### Affiche UEMOA 360")
    st.caption("La grande affiche du projet (six panneaux et chiffres clés), sur toute la période disponible.")
    if st.button("Générer l'affiche", key="a_go"):
        with st.spinner("Dessin de l'affiche..."):
            st.session_state["affiche_png"] = G.en_png(G.construire_affiche(base), 150)
    if "affiche_png" in st.session_state:
        afficher_image(st.session_state["affiche_png"])
        st.download_button("Télécharger l'affiche (PNG)", st.session_state["affiche_png"], "uemoa_360.png", "image/png", key="dl_aff")
    st.divider()
    st.markdown("#### Données et commentaires")
    c1, c2 = st.columns(2)
    c1.download_button("Données filtrées (CSV)", d.drop(columns=["ln_pib_hab"]).to_csv(index=False).encode("utf-8-sig"),
                       "uemoa360_donnees_filtrees.csv", "text/csv", key="dl_csv")
    comm = st.session_state["commentaires"]
    texte = "\n\n".join(f"## {k}\n{v}" for k, v in comm.items() if v.strip()) or "Aucun commentaire pour le moment."
    c2.download_button("Mes commentaires (Markdown)", texte.encode("utf-8"), "commentaires_uemoa360.md", "text/markdown", key="dl_com")


def page_methode(base):
    entete("Méthode et données")
    a0, a1 = int(base["annee"].min()), int(base["annee"].max())
    st.markdown(f"""
**Source.** Banque mondiale, World Development Indicators, huit pays de l'UEMOA (Bénin, Burkina Faso, Côte d'Ivoire, Guinée-Bissau,
Mali, Niger, Sénégal, Togo), {a0} à {a1}, quinze indicateurs sans valeur manquante.

**Définitions utilisées dans les lectures automatiques**
- **Dispersion (convergence sigma)** : écart type du logarithme du PIB par habitant entre les pays, année par année. Si elle baisse, les niveaux de vie se rapprochent.
- **Rattrapage (convergence bêta)** : régression de la croissance annuelle moyenne sur le logarithme du PIB par habitant de départ. Une pente négative va dans le sens du rattrapage. Avec huit pays, le résultat reste indicatif.
- **Écart à la moyenne** : valeur du pays moins la moyenne simple des pays sélectionnés (écart standardisé pour les profils).
- **Position relative** : moyenne des écarts standardisés des indicateurs dont le sens de lecture est clair, le signe étant retourné quand « plus bas » est mieux (mortalité infantile). Résumé descriptif non officiel, tous les indicateurs pesant autant.
- **Chiffres clés de l'Union** : moyennes pondérées par la population pour le PIB par habitant et l'espérance de vie.

**Précautions**
- Les graphiques et les lectures sont **descriptifs** : aucune prévision, aucune relation de cause à effet.
- Les profils sont **relatifs** aux pays sélectionnés : changer la sélection change les écarts.
- Les derniers millésimes des données peuvent être des estimations.
- Les libellés d'unités sont à confirmer dans les métadonnées officielles de la Banque mondiale (notamment l'année de base des dollars constants).
""")
    st.markdown("#### Les graphiques Seaborn utilisés")
    st.dataframe(pd.DataFrame([
        ["Trajectoires", "lineplot", "axes-level"], ["Classement", "barplot", "axes-level"],
        ["Richesse et santé", "lineplot, scatterplot (taille proportionnelle à la population)", "axes-level"],
        ["Convergence", "lineplot", "axes-level"], ["Rattrapage", "regplot, scatterplot", "axes-level"],
        ["Profils", "heatmap, avec ordre des pays donné par clustermap", "axes-level et figure-level"],
        ["Fiche pays", "barplot, lineplot (bande minimum à maximum)", "axes-level"],
        ["Interactif (bonus)", "Plotly : bulles animées et courbes avec infobulle", "hors Seaborn"]],
        columns=["Vue", "Fonctions Seaborn", "Type"]), width="stretch", hide_index=True)
    st.markdown("#### Dictionnaire des indicateurs")
    st.dataframe(pd.DataFrame([[t, D.ETIQUETTES[i], i, {1: "plus haut = mieux", -1: "plus bas = mieux", 0: "sans jugement"}[D.SENS[i]]]
                               for t, lst in D.THEMES.items() for i in lst], columns=["Thème", "Libellé", "Nom dans la base", "Sens de lecture"]),
                 width="stretch", hide_index=True)
    with st.expander("Aperçu de la base"):
        st.dataframe(base.drop(columns=["ln_pib_hab"]), width="stretch", hide_index=True)


# ======================================================================
# 5. Programme principal
# ======================================================================
st.session_state.setdefault("nav", "Accueil")
st.session_state.setdefault("commentaires", charger_commentaires())
base = obtenir_base()
injecter_style(st.session_state["nav"] == "Accueil")

if st.session_state["nav"] == "Accueil":
    page_accueil(base)
else:
    page, pays, periode = barre_laterale(base)
    if not pays:
        st.warning("Sélectionnez au moins un pays dans les filtres.")
        st.stop()
    d = D.selectionner(base, pays, periode[0], periode[1])
    if periode[1] - periode[0] < 2:
        st.warning("Choisissez une période d'au moins trois années.")
        st.stop()
    page = st.session_state["nav"]
    if page == "Tableau de bord":
        page_dashboard(d)
    elif page == "Fiches pays":
        page_pays(d)
    elif page == "Rapport et exports":
        page_rapport(d, base)
    elif page == "Méthode et données":
        page_methode(base)

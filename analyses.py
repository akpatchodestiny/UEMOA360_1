"""
analyses.py : les CALCULS statistiques et les LECTURES AUTOMATIQUES du dashboard.
Chaque fonction `lecture_*` renvoie une liste de phrases (Markdown) construites uniquement à partir des
données affichées : ce sont des constats descriptifs, jamais des prévisions ni des causalités.
"""
import re
import numpy as np
import pandas as pd
from scipy import stats

from donnees import (ETIQUETTES, ETIQ_COURTES, INDICATEURS, SENS, EN_RELATIF, VOLATILS, THEMES, formater, profils)


# ------------------------------------------------------------------
# Petits outils de mise en forme (typographie française)
# ------------------------------------------------------------------
def fr(valeur, decimales=1, signe=False):
    """Nombre à la française : virgule décimale, espace pour les milliers."""
    texte = f"{valeur:+,.{decimales}f}" if signe else f"{valeur:,.{decimales}f}"
    return texte.replace(",", " ").replace(".", ",").replace("+", "+").replace("-", "−")


def liste(noms):
    """« A, B et C »."""
    noms = list(noms)
    if len(noms) <= 1:
        return "".join(noms)
    return ", ".join(noms[:-1]) + " et " + noms[-1]


def unite(indicateur):
    """Unité entre parenthèses dans l'étiquette de l'indicateur."""
    trouve = re.search(r"\((.*?)\)", ETIQUETTES[indicateur])
    return trouve.group(1) if trouve else ""


def libelle_variation(indicateur, v0, v1):
    """Variation entre deux valeurs : en % pour les niveaux, en points ou en unités pour les autres."""
    if indicateur in EN_RELATIF:
        return f"{fr((v1 / v0 - 1) * 100, 0, True)} %"
    u = unite(indicateur)
    if "%" in u:
        return f"{fr(v1 - v0, 1, True)} points"
    return f"{fr(v1 - v0, 1, True)} {u}".strip()


def valeur_libelle(indicateur, v):
    """Valeur avec unité courte, pour les phrases."""
    if indicateur == "population":
        return f"{fr(v / 1e6, 1)} millions"
    if indicateur == "pib_hab":
        return f"{fr(v, 0)} USD"
    u = unite(indicateur)
    if u == "%" or "% du PIB" in u:
        return f"{fr(v, 1)} %"
    return f"{fr(v, 1)} {u}".strip()


# ------------------------------------------------------------------
# Calculs
# ------------------------------------------------------------------
def sigma_serie(d):
    """Dispersion année par année : écart type de ln(PIB/hab.) et rapport plus riche / plus pauvre."""
    g = d.groupby("annee")
    return pd.DataFrame({"sigma": g["ln_pib_hab"].std(), "ratio": g["pib_hab"].max() / g["pib_hab"].min()}).reset_index()


def calcul_rattrapage(d):
    """Niveau de départ et croissance annuelle moyenne de chaque pays, puis régression (None si moins de 4 pays)."""
    a0, a1 = int(d["annee"].min()), int(d["annee"].max())
    p0 = d[d["annee"] == a0].set_index("pays")["pib_hab"]
    p1 = d[d["annee"] == a1].set_index("pays")["pib_hab"]
    beta = pd.DataFrame({"depart": p0, "croissance": np.log(p1 / p0) / (a1 - a0) * 100}).reset_index()
    res = stats.linregress(np.log(beta["depart"]), beta["croissance"]) if len(beta) >= 4 else None
    return beta, res


def rangs(d, indicateur, annee):
    """Rang de chaque pays pour une année (1 = valeur la plus élevée)."""
    s = d[d["annee"] == annee].set_index("pays")[indicateur]
    return s.rank(ascending=False, method="min").astype(int)


def score_position(z):
    """Position relative : moyenne des écarts standardisés, en retournant le signe quand « plus bas » est mieux.
    Seuls les indicateurs avec un sens de lecture clair entrent dans le calcul. Descriptif, non officiel."""
    retenus = [i for i in INDICATEURS if SENS[i] != 0 and i in z.columns]
    return (z[retenus] * pd.Series({i: SENS[i] for i in retenus})).mean(axis=1).sort_values(ascending=False)


# ------------------------------------------------------------------
# Lectures automatiques
# ------------------------------------------------------------------
def lecture_trajectoires(d, indicateur, mode="niveau"):
    a0, a1 = int(d["annee"].min()), int(d["annee"].max())
    v0 = d[d["annee"] == a0].set_index("pays")[indicateur]
    v1 = d[d["annee"] == a1].set_index("pays")[indicateur]
    n = len(v1)
    out = []
    if n == 1:
        p = v1.index[0]
        serie = d.set_index("annee")[indicateur]
        out.append(f"**{p}** : de {valeur_libelle(indicateur, v0.iloc[0])} en {a0} à {valeur_libelle(indicateur, v1.iloc[0])} en {a1} "
                   f"({libelle_variation(indicateur, v0.iloc[0], v1.iloc[0])}).")
        out.append(f"Valeur la plus basse en {int(serie.idxmin())}, la plus haute en {int(serie.idxmax())}.")
        return out
    pmax, pmin = v1.idxmax(), v1.idxmin()
    out.append(f"En {a1}, la valeur la plus élevée est celle de **{pmax}** ({valeur_libelle(indicateur, v1[pmax])}) "
               f"et la plus basse celle de **{pmin}** ({valeur_libelle(indicateur, v1[pmin])}).")
    if indicateur in EN_RELATIF and v1[pmin] > 0:
        out.append(f"Le rapport entre les deux extrêmes est de × {fr(v1[pmax] / v1[pmin], 1)} "
                   f"(× {fr(v0.max() / v0.min(), 1)} en {a0}).")
    var = (v1 / v0 - 1) * 100 if indicateur in EN_RELATIF else (v1 - v0)
    haut, bas = var.idxmax(), var.idxmin()
    out.append(f"Entre {a0} et {a1}, la plus forte hausse est celle de **{haut}** ({libelle_variation(indicateur, v0[haut], v1[haut])}) ; "
               f"la plus faible évolution est celle de **{bas}** ({libelle_variation(indicateur, v0[bas], v1[bas])}).")
    out.append(f"La moyenne simple des {n} pays passe de {valeur_libelle(indicateur, v0.mean())} à {valeur_libelle(indicateur, v1.mean())}.")
    if v0.idxmax() != v1.idxmax():
        out.append(f"Le premier rang change : **{v0.idxmax()}** en {a0}, **{v1.idxmax()}** en {a1}.")
    else:
        out.append(f"**{v1.idxmax()}** occupe le premier rang au début comme à la fin de la période.")
    if mode == "indice":
        ind = v1 / v0 * 100
        out.append(f"En indice (base 100 en {a0}), la courbe la plus haute est celle de {ind.idxmax()} ({fr(ind.max(), 0)}) "
                   f"et la plus basse celle de {ind.idxmin()} ({fr(ind.min(), 0)}). Au dessus de 100 : hausse depuis {a0}.")
    if mode == "ecart":
        out.append("La courbe se lit par rapport à zéro : au dessus, le pays dépasse la moyenne simple des pays sélectionnés ; en dessous, il est plus bas.")
    if indicateur in VOLATILS:
        out.append("Indicateur très volatil : une année isolée dit peu de choses, il vaut mieux lire les tendances (le lissage sur trois ans aide).")
    if indicateur == "croissance_pib" and a0 <= 2020 <= a1:
        out.append("L'année 2020 est marquée par la crise sanitaire mondiale, ce qui pèse sur plusieurs courbes.")
    return out


def lecture_classement(d, indicateur, annee, annee_ref):
    s = d[d["annee"] == annee].set_index("pays")[indicateur].sort_values(ascending=False)
    n = len(s)
    out = [f"En {annee}, **{s.index[0]}** est en tête ({valeur_libelle(indicateur, s.iloc[0])}) et **{s.index[-1]}** ferme la marche "
           f"({valeur_libelle(indicateur, s.iloc[-1])})."]
    if SENS[indicateur] == -1:
        out.append("Pour cet indicateur, le rang 1 correspond à la valeur la plus élevée, donc à la situation la moins favorable.")
    if s.iloc[-1] > 0 and indicateur in EN_RELATIF | {"electricite", "internet", "mortalite_infantile"}:
        out.append(f"L'écart entre le premier et le dernier est de × {fr(s.iloc[0] / s.iloc[-1], 1)}.")
    moy = s.mean()
    au_dessus = s[s > moy].index.tolist()
    out.append(f"La moyenne simple est de {valeur_libelle(indicateur, moy)} : {len(au_dessus)} pays sur {n} la dépassent"
               + (f" ({liste(au_dessus)})." if 0 < len(au_dessus) < n else "."))
    if annee_ref < annee:
        r0, r1 = rangs(d, indicateur, annee_ref), rangs(d, indicateur, annee)
        delta = (r0 - r1)                      # positif : le pays a gagné des places
        if delta.abs().max() == 0:
            out.append(f"Aucun changement de rang entre {annee_ref} et {annee}.")
        else:
            g, p = delta.idxmax(), delta.idxmin()
            if delta[g] > 0:
                out.append(f"Depuis {annee_ref}, **{g}** gagne le plus de places ({int(delta[g])} place{'s' if delta[g] > 1 else ''}).")
            if delta[p] < 0:
                out.append(f"**{p}** en perd le plus ({int(-delta[p])} place{'s' if -delta[p] > 1 else ''}).")
    return out


def lecture_preston(d, annee):
    a0 = int(d["annee"].min())
    out = []
    x, y = d["ln_pib_hab"], d["esperance_vie"]
    r = x.corr(y)
    pente = stats.linregress(x, y).slope
    out.append(f"Sur l'ensemble des observations de {a0} à {int(d['annee'].max())}, la corrélation entre le logarithme du PIB par habitant "
               f"et l'espérance de vie est de {fr(r, 2)}. En moyenne, un doublement du PIB par habitant s'associe à "
               f"{fr(pente * np.log(2), 1, True)} an(s) d'espérance de vie. Ces observations ne sont pas indépendantes : lecture descriptive.")
    v0 = d[d["annee"] == a0].set_index("pays")
    v1 = d[d["annee"] == annee].set_index("pays")
    if annee > a0 and len(v1) >= 2:
        gain = (v1["esperance_vie"] - v0["esperance_vie"])
        croiss = (v1["pib_hab"] / v0["pib_hab"] - 1) * 100
        g, p = gain.idxmax(), gain.idxmin()
        out.append(f"Entre {a0} et {annee}, **{g}** gagne le plus d'années de vie ({fr(gain[g], 1, True)} ans, PIB/hab. {fr(croiss[g], 0, True)} %) ; "
                   f"**{p}** le moins ({fr(gain[p], 1, True)} ans, PIB/hab. {fr(croiss[p], 0, True)} %).")
        if croiss.idxmax() != g:
            out.append(f"Le pays dont le PIB par habitant progresse le plus est **{croiss.idxmax()}** ({fr(croiss.max(), 0, True)} %), "
                       "sans être celui dont l'espérance de vie progresse le plus : la richesse n'est pas le seul facteur.")
    out.append("Association, pas causalité : la courbe de Preston décrit un lien statistique entre niveau de vie et santé.")
    return out


def lecture_convergence(d):
    s = sigma_serie(d)
    a0, a1 = int(s["annee"].iloc[0]), int(s["annee"].iloc[-1])
    s0, s1 = s["sigma"].iloc[0], s["sigma"].iloc[-1]
    var = (s1 / s0 - 1) * 100
    if abs(var) < 5:
        sens = "reste à peu près stable"
    else:
        sens = "baisse" if var < 0 else "augmente"
    out = [f"La dispersion du PIB par habitant (écart type du logarithme) {sens} : {fr(s0, 2)} en {a0}, {fr(s1, 2)} en {a1} ({fr(var, 0, True)} %).",
           f"Elle atteint son minimum en {int(s.loc[s['sigma'].idxmin(), 'annee'])} ({fr(s['sigma'].min(), 2)}) et son maximum en {int(s.loc[s['sigma'].idxmax(), 'annee'])} ({fr(s['sigma'].max(), 2)}).",
           f"Le rapport entre le pays le plus riche et le plus pauvre passe de × {fr(s['ratio'].iloc[0], 1)} à × {fr(s['ratio'].iloc[-1], 1)}."]
    if var < -5:
        out.append("Les économies se rapprochent donc en niveau de vie moyen : c'est la convergence dite sigma.")
    elif var > 5:
        out.append("Les économies s'éloignent les unes des autres : il n'y a pas de convergence sigma sur la période.")
    else:
        out.append("Pas de rapprochement net ni d'éloignement net sur la période.")
    out.append("Avec peu de pays, un seul pays très atypique peut faire bouger la dispersion : à lire avec prudence.")
    return out


def lecture_rattrapage(d):
    beta, res = calcul_rattrapage(d)
    if res is None:
        return ["Il faut au moins quatre pays pour estimer un rattrapage."]
    a0, a1 = int(d["annee"].min()), int(d["annee"].max())
    out = []
    if res.slope < 0:
        out.append("La pente est négative : elle irait dans le sens d'un rattrapage (les pays les plus pauvres au départ croissent un peu plus vite).")
    else:
        out.append("La pente est positive : elle irait dans le sens contraire d'un rattrapage (les pays les plus riches au départ croissent un peu plus vite).")
    if res.rvalue ** 2 < 0.05:
        out.append("Le niveau de départ n'explique presque rien de la croissance observée : le lien est quasi nul.")
    out.append(f"Pente = {fr(res.slope, 2)} ; R² = {fr(res.rvalue ** 2, 2)} ; p = {fr(res.pvalue, 2)} ; n = {len(beta)} pays.")
    if res.pvalue < 0.05:
        out.append("Au seuil de 5 %, la pente est statistiquement différente de zéro, mais avec si peu de pays le résultat reste indicatif.")
    else:
        out.append("Au seuil de 5 %, on ne peut pas conclure à un lien : avec si peu de pays, la tendance reste indicative.")
    beta = beta.assign(attendu=res.intercept + res.slope * np.log(beta["depart"]))
    beta["ecart"] = beta["croissance"] - beta["attendu"]
    h, b = beta.loc[beta["ecart"].idxmax()], beta.loc[beta["ecart"].idxmin()]
    out.append(f"Croissance annuelle moyenne la plus rapide : **{beta.loc[beta['croissance'].idxmax(), 'pays']}** ({fr(beta['croissance'].max(), 1)} % par an) ; "
               f"la plus lente : **{beta.loc[beta['croissance'].idxmin(), 'pays']}** ({fr(beta['croissance'].min(), 1)} % par an), entre {a0} et {a1}.")
    out.append(f"Par rapport à ce que prédit son niveau de départ, **{h['pays']}** fait mieux que la droite et **{b['pays']}** moins bien.")
    return out


def similitudes(z):
    """Paires de pays les plus proches et les plus éloignées (distance euclidienne entre profils standardisés)."""
    pays = z.index.tolist()
    m = z.values
    paires = []
    for i in range(len(pays)):
        for j in range(i + 1, len(pays)):
            paires.append((float(np.linalg.norm(m[i] - m[j])), pays[i], pays[j]))
    paires.sort()
    return paires


def lecture_profils(d):
    moyennes, z = profils(d)
    if len(z) < 3:
        return ["Il faut au moins trois pays pour comparer des profils."]
    p = similitudes(z)
    sc = score_position(z)
    out = [f"Les deux pays aux profils les plus proches sont **{p[0][1]}** et **{p[0][2]}** ; les plus éloignés sont **{p[-1][1]}** et **{p[-1][2]}**.",
           f"Position relative moyenne (indicateurs à sens de lecture clair, en écarts types par rapport aux pays sélectionnés) : "
           f"**{sc.index[0]}** est en tête ({fr(sc.iloc[0], 2, True)}), **{sc.index[-1]}** ferme la marche ({fr(sc.iloc[-1], 2, True)}).",
           "Chaque case compare un pays à la moyenne des pays sélectionnés : les écarts sont relatifs, pas absolus. Un pays « en dessous de la moyenne » peut très bien progresser.",
           "Ce score est un résumé descriptif non officiel : les indicateurs ont le même poids, et ceux sans sens de lecture évident (inflation, structure de l'économie, démographie) en sont exclus."]
    return out


def fiche_pays(d, pays):
    """Éléments de la fiche d'un pays : lignes de rang, atouts, points de vigilance, caractéristiques structurelles."""
    moyennes, z = profils(d)
    n = len(z)
    a1 = int(d["annee"].max())
    lignes = []
    for ind in INDICATEURS:
        rang = int(moyennes[ind].rank(ascending=False, method="min")[pays])
        lignes.append({"Indicateur": ETIQ_COURTES[ind], "Valeur": formater(ind, moyennes.loc[pays, ind]),
                       "Moyenne des pays": formater(ind, moyennes[ind].mean()), "Rang": f"{rang} sur {n}",
                       "Écart (écarts types)": round(float(z.loc[pays, ind]), 2), "_ind": ind})
    tableau = pd.DataFrame(lignes)
    clairs = [i for i in INDICATEURS if SENS[i] != 0]
    favor = pd.Series({i: z.loc[pays, i] * SENS[i] for i in clairs}).sort_values(ascending=False)
    neutres = pd.Series({i: z.loc[pays, i] for i in INDICATEURS if SENS[i] == 0})
    neutres = neutres.reindex(neutres.abs().sort_values(ascending=False).index)
    out = {"tableau": tableau, "z": z, "moyennes": moyennes, "n": n, "annee": a1}
    out["atouts"] = [ETIQ_COURTES[i] for i in favor.index[:3] if favor[i] > 0]
    out["vigilance"] = [ETIQ_COURTES[i] for i in favor.index[::-1][:3] if favor[i] < 0]
    out["structure"] = [(ETIQ_COURTES[i], neutres[i]) for i in neutres.index[:3]]
    sc = score_position(z)
    out["score"] = float(sc[pays])
    out["rang_score"] = int(sc.rank(ascending=False)[pays])
    return out


def lecture_pays(d, pays):
    f = fiche_pays(d, pays)
    a0, a1 = int(d["annee"].min()), int(d["annee"].max())
    dp = d[d["pays"] == pays].set_index("annee")
    out = [f"Entre {a0} et {a1}, le PIB par habitant de **{pays}** évolue de {valeur_libelle('pib_hab', dp.loc[a0, 'pib_hab'])} à "
           f"{valeur_libelle('pib_hab', dp.loc[a1, 'pib_hab'])} ({libelle_variation('pib_hab', dp.loc[a0, 'pib_hab'], dp.loc[a1, 'pib_hab'])}) ; "
           f"son espérance de vie passe de {fr(dp.loc[a0, 'esperance_vie'], 1)} à {fr(dp.loc[a1, 'esperance_vie'], 1)} ans."]
    if f["n"] >= 3:
        out.append(f"Position relative moyenne : rang **{f['rang_score']} sur {f['n']}** parmi les pays sélectionnés ({fr(f['score'], 2, True)} écarts types).")
        if f["atouts"]:
            out.append("Points où le pays se situe le mieux : " + liste(f["atouts"]) + ".")
        if f["vigilance"]:
            out.append("Points de vigilance (par rapport aux autres pays) : " + liste(f["vigilance"]) + ".")
        s = [f"{nom} {'au dessus' if v > 0 else 'en dessous'} de la moyenne" for nom, v in f["structure"] if abs(v) >= 0.5]
        if s:
            out.append("Traits structurels marqués, sans jugement de valeur : " + liste(s) + ".")
    return out

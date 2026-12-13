"""
donnees.py : tout ce qui concerne les DONNÉES du dashboard UEMOA 360.
Constantes (couleurs, libellés, groupes), lecture contrôlée de la base, calculs de base.
"""
import numpy as np                      # calcul numérique
import pandas as pd                     # tableaux de données

# ------------------------------------------------------------------
# Constantes du projet (les mêmes que dans le notebook du projet)
# ------------------------------------------------------------------
COULEURS = {                            # une couleur FIXE par pays, partout dans l'application
    "Côte d'Ivoire": "#f47230", "Bénin": "#257de0", "Burkina Faso": "#00b894", "Guinée-Bissau": "#f2a600",
    "Mali": "#ee7fac", "Niger": "#008a17", "Sénégal": "#6a4ce2", "Togo": "#ec4647",
}
ORDRE_PAYS = list(COULEURS)             # liste des pays, dans l'ordre du dictionnaire
GROUPES = {                             # côtier ou enclavé
    "Côte d'Ivoire": "Côtier", "Bénin": "Côtier", "Guinée-Bissau": "Côtier", "Sénégal": "Côtier", "Togo": "Côtier",
    "Burkina Faso": "Enclavé", "Mali": "Enclavé", "Niger": "Enclavé",
}
GROUPE_COULEURS = {"Côtier": "#3d3d3d", "Enclavé": "#c25e00"}
ENCRE, ENCRE_2, GRILLE, AXE = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
ORANGE, ORANGE_FONCE, ORANGE_PALE = "#e8710a", "#c25e00", "#fdf1e6"

THEMES = {
    "Économie": ["pib_hab", "croissance_pib", "inflation", "commerce_pib", "ide_pib", "agriculture_pib", "industrie_pib"],
    "Démographie": ["population", "urbanisation", "fecondite"],
    "Santé": ["esperance_vie", "mortalite_infantile", "depenses_sante"],
    "Accès": ["electricite", "internet"],
}
INDICATEURS = [i for liste in THEMES.values() for i in liste]      # liste à plat des 15 indicateurs

ETIQUETTES = {                          # libellé avec unité
    "pib_hab": "PIB par habitant (USD constants)", "croissance_pib": "Croissance du PIB (%)",
    "inflation": "Inflation (%)", "commerce_pib": "Commerce (% du PIB)", "ide_pib": "IDE entrants (% du PIB)",
    "agriculture_pib": "Agriculture (% du PIB)", "industrie_pib": "Industrie (% du PIB)",
    "population": "Population (habitants)", "urbanisation": "Urbanisation (%)",
    "fecondite": "Fécondité (enfants par femme)", "esperance_vie": "Espérance de vie (ans)",
    "mortalite_infantile": "Mortalité infantile (pour 1000)", "depenses_sante": "Dépenses de santé (% du PIB)",
    "electricite": "Accès à l'électricité (%)", "internet": "Utilisateurs d'internet (%)",
}
ETIQ_COURTES = {
    "pib_hab": "PIB/hab. (USD)", "croissance_pib": "Croissance (%)", "inflation": "Inflation (%)",
    "commerce_pib": "Commerce (% PIB)", "ide_pib": "IDE (% PIB)", "agriculture_pib": "Agriculture (% PIB)",
    "industrie_pib": "Industrie (% PIB)", "population": "Population (M)", "urbanisation": "Urbanisation (%)",
    "fecondite": "Fécondité (enf./femme)", "esperance_vie": "Espér. de vie (ans)",
    "mortalite_infantile": "Mortalité inf. (pour 1000)", "depenses_sante": "Santé (% PIB)",
    "electricite": "Électricité (%)", "internet": "Internet (%)",
}
# Sens de lecture : +1 plus c'est haut, mieux c'est ; -1 plus c'est bas, mieux c'est ; 0 pas de jugement de valeur
SENS = {
    "pib_hab": 1, "croissance_pib": 1, "inflation": 0, "commerce_pib": 0, "ide_pib": 0, "agriculture_pib": 0,
    "industrie_pib": 0, "population": 0, "urbanisation": 0, "fecondite": 0, "esperance_vie": 1,
    "mortalite_infantile": -1, "depenses_sante": 0, "electricite": 1, "internet": 1,
}
# Indicateurs très volatils (lissage proposé) et indicateurs pour lesquels un indice base 100 n'a pas de sens
VOLATILS = {"croissance_pib", "inflation", "ide_pib"}
NON_INDEXABLES = {"croissance_pib", "inflation", "ide_pib"}
# Variation exprimée en % pour ces niveaux, en points pour tous les autres indicateurs
EN_RELATIF = {"pib_hab", "population"}

COLONNES_ATTENDUES = ["iso3", "pays", "annee"] + INDICATEURS


def lire_base(source):
    """Lit le CSV (chemin ou fichier téléversé), contrôle sa structure et ajoute les colonnes dérivées."""
    base = pd.read_csv(source, encoding="utf-8-sig")               # utf-8-sig : tolère le BOM ajouté par Excel
    absentes = set(COLONNES_ATTENDUES) - set(base.columns)
    if absentes:
        raise ValueError(f"Colonnes absentes dans la base : {sorted(absentes)}")
    inconnus = set(base["pays"]) - set(COULEURS)
    if inconnus:
        raise ValueError(f"Noms de pays inconnus : {sorted(inconnus)}. Vérifier les accents et l'apostrophe.")
    if base[INDICATEURS].isna().sum().sum() > 0:
        raise ValueError("La base contient des valeurs manquantes : elle doit être complète.")
    base = base.sort_values(["pays", "annee"]).reset_index(drop=True)
    base["groupe"] = base["pays"].map(GROUPES)
    base["ln_pib_hab"] = np.log(base["pib_hab"])
    return base


def selectionner(base, pays, annee_debut, annee_fin):
    """Filtre la base sur les pays et la période choisis (copie : la base d'origine reste intacte)."""
    masque = base["pays"].isin(pays) & base["annee"].between(annee_debut, annee_fin)
    return base[masque].copy()


def profils(d, annee_fin=None):
    """Moyennes sur les trois dernières années de la sélection, puis écarts standardisés (z-scores)."""
    annee_fin = int(d["annee"].max()) if annee_fin is None else annee_fin
    recent = d[d["annee"] >= annee_fin - 2]
    moyennes = recent.groupby("pays")[INDICATEURS].mean()
    ecart_type = moyennes.std().replace(0, np.nan)
    z = ((moyennes - moyennes.mean()) / ecart_type).fillna(0)
    return moyennes, z


def formater(nom, valeur):
    """Valeur mise en forme selon l'indicateur."""
    if nom == "population":
        return f"{valeur / 1e6:.1f} M"
    if nom == "pib_hab":
        return f"{valeur:,.0f}".replace(",", " ")
    return f"{valeur:.1f}"


def kpi_union(base):
    """Quatre chiffres clés de l'Union (première et dernière année de la base)."""
    a0, a1 = int(base["annee"].min()), int(base["annee"].max())
    d0, d1 = base[base["annee"] == a0], base[base["annee"] == a1]
    res = {"a0": a0, "a1": a1}
    res["pop0"], res["pop1"] = d0["population"].sum(), d1["population"].sum()
    res["pib0"] = np.average(d0["pib_hab"], weights=d0["population"])
    res["pib1"] = np.average(d1["pib_hab"], weights=d1["population"])
    res["vie0"] = np.average(d0["esperance_vie"], weights=d0["population"])
    res["vie1"] = np.average(d1["esperance_vie"], weights=d1["population"])
    res["ratio0"] = d0["pib_hab"].max() / d0["pib_hab"].min()
    res["ratio1"] = d1["pib_hab"].max() / d1["pib_hab"].min()
    return res

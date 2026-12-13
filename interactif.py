"""
interactif.py : graphiques INTERACTIFS avec Plotly (bonus, hors du périmètre Seaborn).
Seaborn produit des images ; Plotly produit des graphiques qui réagissent à la souris (infobulles, zoom, animation).
"""
import plotly.express as px

from donnees import COULEURS, ORDRE_PAYS, ETIQUETTES

POLICE = dict(family="Source Sans Pro, Arial, sans-serif", color="#191919")


def _etiquettes():
    e = dict(ETIQUETTES)
    e.update({"annee": "Année", "pays": "Pays", "groupe": "Groupe"})
    return e


def _habiller(fig, hauteur=560):
    fig.update_layout(template="plotly_white", font=POLICE, height=hauteur, margin=dict(l=10, r=10, t=50, b=10),
                      legend_title_text="", paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
    fig.update_xaxes(gridcolor="#e7e7e7", zerolinecolor="#c2c2c2")
    fig.update_yaxes(gridcolor="#e7e7e7", zerolinecolor="#c2c2c2")
    return fig


def fig_bulles(d, x="pib_hab", y="esperance_vie", log_x=True):
    """Nuage de bulles animé année par année (taille = population), façon Gapminder. Infobulle au survol."""
    t = d.sort_values(["annee", "pays"]).copy()
    pays = [p for p in ORDRE_PAYS if p in set(t["pays"])]
    marge_x = (t[x].max() - t[x].min()) * 0.08
    marge_y = (t[y].max() - t[y].min()) * 0.10 + 1e-9
    plage_x = [t[x].min() * 0.85, t[x].max() * 1.15] if log_x else [t[x].min() - marge_x, t[x].max() + marge_x]
    fig = px.scatter(t, x=x, y=y, animation_frame="annee", animation_group="pays", size="population", size_max=60,
                     color="pays", color_discrete_map=COULEURS, category_orders={"pays": pays},
                     hover_name="pays", hover_data={"population": ":,.0f", "pays": False, "annee": False, x: ":,.1f", y: ":,.1f"},
                     log_x=log_x, range_x=plage_x, range_y=[t[y].min() - marge_y, t[y].max() + marge_y], labels=_etiquettes())
    fig.update_traces(marker=dict(line=dict(width=1.2, color="white"), opacity=0.92))
    if fig.layout.updatemenus:                          # vitesse de l'animation : 450 ms par année
        fig.layout.updatemenus[0].buttons[0].args[1]["frame"]["duration"] = 450
        fig.layout.updatemenus[0].buttons[0].args[1]["transition"]["duration"] = 300
    fig.update_layout(title=dict(text="Appuyez sur ▶ pour voir les pays évoluer année par année", x=0, font=dict(size=15)))
    return _habiller(fig, 620)


def fig_lignes(d, indicateur):
    """Courbes interactives : infobulle commune à tous les pays, clic sur la légende pour masquer un pays."""
    pays = [p for p in ORDRE_PAYS if p in set(d["pays"])]
    fig = px.line(d.sort_values(["pays", "annee"]), x="annee", y=indicateur, color="pays", color_discrete_map=COULEURS,
                  category_orders={"pays": pays}, line_dash="groupe", line_dash_map={"Côtier": "solid", "Enclavé": "dash"},
                  labels=_etiquettes(), markers=True)
    fig.update_traces(line=dict(width=2.6), marker=dict(size=6))
    fig.update_layout(hovermode="x unified", title=dict(text=ETIQUETTES[indicateur], x=0, font=dict(size=15)))
    return _habiller(fig, 520)

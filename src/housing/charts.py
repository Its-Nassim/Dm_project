"""Graphiques Altair de l'application.

Règles communes : une seule échelle par graphique, couleurs fixes par classe de prix,
dégradé bleu pour une quantité, bleu-gris-rouge pour une corrélation, infobulle partout.
"""
from __future__ import annotations

import altair as alt
import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score, roc_curve

from .config import (CLASS_COLORS, CLASS_NAMES, FEATURE_LABELS, GRID, INK, MUTED,
                     SERIES_BLUE)

CLASS_SCALE = alt.Scale(domain=list(CLASS_NAMES.values()), range=list(CLASS_COLORS.values()))
NUMBER_LOCALE = {"decimal": ",", "thousands": "\u202f", "grouping": [3],
                 "currency": ["", "\u00a0$"], "percent": "\u00a0%"}
BLUES = ["#cce3fd", "#84b9f3", "#338ced", "#1b64be", "#0e3d7e"]


def _style(chart: alt.Chart, height: int) -> alt.Chart:
    return (chart.properties(height=height)
            .configure(locale={"number": NUMBER_LOCALE})
            .configure_axis(gridColor=GRID, domainColor="#c2c2c2", tickColor="#c2c2c2",
                            labelColor=MUTED, titleColor=MUTED, titleFontWeight="normal",
                            labelFontSize=12, titleFontSize=12, labelLimit=220)
            .configure_legend(labelColor=MUTED, titleColor=MUTED, labelLimit=260)
            .configure_view(stroke=None))


def probabilities(values: dict[int, float]) -> alt.Chart:
    """Probabilité de chaque classe, dans l'ordre des classes."""
    data = pd.DataFrame({"Classe": [CLASS_NAMES[c] for c in values],
                         "Probabilité": list(values.values())})
    base = alt.Chart(data).encode(
        y=alt.Y("Classe:N", sort=None, title=None),
        x=alt.X("Probabilité:Q", scale=alt.Scale(domain=[0, 1.08]),
                axis=alt.Axis(format="%", values=[0, .25, .5, .75, 1]), title=None),
        tooltip=["Classe", alt.Tooltip("Probabilité:Q", format=".1%")])
    bars = base.mark_bar(size=18, cornerRadiusEnd=4).encode(
        color=alt.Color("Classe:N", scale=CLASS_SCALE, legend=None))
    labels = base.mark_text(align="left", dx=6, color=INK).encode(
        text=alt.Text("Probabilité:Q", format=".0%"))
    return _style(bars + labels, 170)


def price_bands(prices: np.ndarray, classes: np.ndarray, current: float) -> alt.Chart:
    """Classe prédite du même logement selon le prix demandé."""
    cuts = np.flatnonzero(np.diff(classes)) + 1
    starts, ends = np.r_[0, cuts], np.r_[cuts, len(prices) - 1]
    data = pd.DataFrame({"de": prices[starts], "a": prices[ends],
                         "Classe": [CLASS_NAMES[int(c)] for c in classes[starts]]})
    x = alt.X("de:Q", title="Prix demandé ($)", axis=alt.Axis(format=",.0f", tickCount=5, grid=False),
              scale=alt.Scale(domain=[float(prices[0]), float(prices[-1])], nice=False))
    bands = alt.Chart(data).mark_bar(height=26, stroke="#ffffff", strokeWidth=2).encode(
        x=x, x2="a:Q",
        color=alt.Color("Classe:N", scale=CLASS_SCALE,
                        legend=alt.Legend(orient="top", title=None, columns=2)),
        tooltip=["Classe", alt.Tooltip("de:Q", format=",.0f", title="à partir de ($)"),
                 alt.Tooltip("a:Q", format=",.0f", title="jusqu'à ($)")])
    marker = alt.Chart(pd.DataFrame({"p": [current]})).mark_rule(
        color=INK, strokeWidth=3).encode(
        x="p:Q", y=alt.value(-6), y2=alt.value(26), tooltip=alt.Tooltip("p:Q", format=",.0f", title="prix saisi ($)"))
    return _style(bands + marker, 170)


def _is_year(column: str) -> bool:
    return column == "yr_built"


def histogram(data: pd.DataFrame, column: str, log: bool) -> alt.Chart:
    """Distribution d'une variable numérique (classes calculées ici, pas dans le navigateur)."""
    values = data[column].to_numpy(dtype=float)
    if log:
        values = values[values > 0]
        edges = np.geomspace(values.min(), values.max(), 41) if len(values) else np.array([1, 2])
    else:
        distinct = np.unique(values)
        if 1 < len(distinct) <= 40:
            step = np.diff(distinct).min()
            edges = np.arange(distinct[0] - step / 2, distinct[-1] + step, step)
        else:
            edges = np.histogram_bin_edges(values, bins=40)
    counts, edges = np.histogram(values, bins=edges)
    bins = pd.DataFrame({"de": edges[:-1], "a": edges[1:], "Logements": counts})
    chart = alt.Chart(bins).mark_bar(color=SERIES_BLUE, stroke="#ffffff", strokeWidth=1).encode(
        x=alt.X("de:Q", title=FEATURE_LABELS[column],
                axis=alt.Axis(format=",.0f" if not _is_year(column) else "d", grid=False, tickCount=8),
                scale=alt.Scale(type="log" if log else "linear", nice=False, zero=False,
                                domain=[float(edges[0]), float(edges[-1])])),
        x2="a:Q", y=alt.Y("Logements:Q", title="Logements"), y2=alt.datum(0),
        tooltip=[alt.Tooltip("de:Q", format=",.2~f"), alt.Tooltip("a:Q", format=",.2~f", title="à"),
                 alt.Tooltip("Logements:Q", format=",")])
    return _style(chart, 300)


def frequencies(data: pd.DataFrame, column: str, top: int = 20) -> alt.Chart:
    """Effectif de chaque modalité ; les codes postaux sont limités aux plus fréquents."""
    counts = data[column].value_counts()
    if column == "price_category":
        counts = counts.reindex(list(CLASS_NAMES), fill_value=0).rename(CLASS_NAMES)
    elif column in ("waterfront", "renovated"):
        counts = counts.reindex([0, 1], fill_value=0).rename({0: "Non", 1: "Oui"})
    elif column == "zipcode":
        counts = counts.head(top)
    else:
        counts = counts.sort_index()
    table = pd.DataFrame({"Modalité": counts.index.astype(str), "Logements": counts.to_numpy()})
    table["Part"] = table["Logements"] / max(len(data), 1)
    base = alt.Chart(table).encode(
        y=alt.Y("Modalité:N", sort=None, title=None),
        x=alt.X("Logements:Q", title="Logements", axis=alt.Axis(format=",.0f", tickCount=6)),
        tooltip=["Modalité", alt.Tooltip("Logements:Q", format=","),
                 alt.Tooltip("Part:Q", format=".1%")])
    color = (alt.Color("Modalité:N", scale=CLASS_SCALE, legend=None)
             if column == "price_category" else alt.value(SERIES_BLUE))
    bars = base.mark_bar(size=16, cornerRadiusEnd=4).encode(color=color)
    labels = base.mark_text(align="left", dx=5, color=MUTED).encode(
        text=alt.Text("Part:Q", format=".1%"))
    return _style(bars + labels, 28 * len(table) + 60)


def correlation(data: pd.DataFrame, method: str) -> alt.Chart:
    """Matrice de corrélation ; gris au centre, bleu et rouge aux extrêmes."""
    matrix = data.corr(method=method)
    names = [FEATURE_LABELS[c] for c in matrix.columns]
    long = matrix.set_axis(names).set_axis(names, axis=1).rename_axis("Ligne").reset_index()
    long = long.melt("Ligne", var_name="Colonne", value_name="r").dropna()
    base = alt.Chart(long).encode(
        x=alt.X("Colonne:N", sort=names, title=None,
                axis=alt.Axis(labelAngle=-45, labelOverlap=False)),
        y=alt.Y("Ligne:N", sort=names, title=None, axis=alt.Axis(labelOverlap=False)),
        tooltip=["Ligne", "Colonne", alt.Tooltip("r:Q", format=".2f")])
    cells = base.mark_rect(stroke="#ffffff", strokeWidth=2).encode(
        color=alt.Color("r:Q", title="Corrélation", scale=alt.Scale(
            domain=[-1, 0, 1], range=["#dc3c3d", "#efefef", "#257de0"])))
    labels = base.mark_text(fontSize=11).encode(
        text=alt.Text("r:Q", format=".2f"),
        color=alt.condition("abs(datum.r) > 0.9", alt.value("#ffffff"), alt.value(INK)))
    return _style(cells + labels, 520)


def model_scores(table: pd.DataFrame, metric: str, title: str) -> alt.Chart:
    """Une métrique pour les six modèles, du meilleur au moins bon."""
    data = table[[metric]].astype(float).reset_index().sort_values(metric, ascending=False)
    base = alt.Chart(data).encode(
        y=alt.Y("Modèle:N", sort=None, title=None),
        x=alt.X(f"{metric}:Q", title=title, scale=alt.Scale(domain=[0, 1.05], nice=False),
                axis=alt.Axis(values=[0, .2, .4, .6, .8, 1], format=".1f")),
        tooltip=["Modèle", alt.Tooltip(f"{metric}:Q", format=".3f", title=title)])
    return _style(base.mark_bar(size=18, cornerRadiusEnd=4, color=SERIES_BLUE)
                  + base.mark_text(align="left", dx=5, color=INK).encode(
                      text=alt.Text(f"{metric}:Q", format=".3f")), 230)


def confusion(matrix: np.ndarray) -> alt.Chart:
    """Matrice de confusion : part de chaque classe réelle et effectif."""
    share = matrix / matrix.sum(axis=1, keepdims=True)
    names = list(CLASS_NAMES.values())
    data = pd.DataFrame([{"Réel": names[i], "Prédit": names[j], "Effectif": int(matrix[i, j]),
                          "Part": share[i, j]} for i in range(4) for j in range(4)])
    base = alt.Chart(data).encode(
        x=alt.X("Prédit:N", sort=names, title="Classe prédite",
                axis=alt.Axis(labelAngle=-30, labelOverlap=False)),
        y=alt.Y("Réel:N", sort=names, title="Classe réelle"),
        tooltip=["Réel", "Prédit", alt.Tooltip("Effectif:Q", format=","),
                 alt.Tooltip("Part:Q", format=".1%")])
    cells = base.mark_rect(stroke="#ffffff", strokeWidth=2).encode(
        color=alt.Color("Part:Q", legend=None, scale=alt.Scale(domain=[0, 1], range=BLUES)))
    labels = base.mark_text(fontSize=13).encode(
        text=alt.Text("Effectif:Q", format=","),
        color=alt.condition("datum.Part > 0.55", alt.value("#ffffff"), alt.value(INK)))
    return _style(cells + labels, 400)


def roc(predictions: pd.DataFrame) -> alt.Chart:
    """Courbes ROC un-contre-tous du modèle final."""
    parts = []
    for class_id, name in CLASS_NAMES.items():
        truth, score = predictions["y_true"] == class_id, predictions[f"proba_{class_id}"]
        fpr, tpr, _ = roc_curve(truth, score)
        keep = np.unique(np.linspace(0, len(fpr) - 1, 150).astype(int))
        auc = f"{roc_auc_score(truth, score):.3f}".replace(".", ",")
        label = f"{name} (AUC {auc})"
        parts.append(pd.DataFrame({"x": fpr[keep], "y": tpr[keep], "Classe": label}))
    data = pd.concat(parts)
    labels = list(dict.fromkeys(data["Classe"]))
    lines = alt.Chart(data).mark_line(strokeWidth=2).encode(
        x=alt.X("x:Q", title="Taux de faux positifs", scale=alt.Scale(domain=[0, 1])),
        y=alt.Y("y:Q", title="Taux de vrais positifs", scale=alt.Scale(domain=[0, 1])),
        color=alt.Color("Classe:N", sort=labels, title=None,
                        scale=alt.Scale(domain=labels, range=list(CLASS_COLORS.values())),
                        legend=alt.Legend(orient="bottom", columns=2)),
        tooltip=["Classe", alt.Tooltip("x:Q", format=".2f", title="faux positifs"),
                 alt.Tooltip("y:Q", format=".2f", title="vrais positifs")])
    chance = alt.Chart(pd.DataFrame({"x": [0, 1], "y": [0, 1]})).mark_line(
        color="#c2c2c2", strokeDash=[4, 4]).encode(x="x:Q", y="y:Q")
    return _style(chance + lines, 400)


def contributions(values: dict[str, float]) -> alt.Chart:
    """Effet de chaque groupe de variables : rouge vers « trop cher », bleu vers « moins cher »."""
    data = pd.DataFrame({"Groupe": list(values), "Effet": list(values.values())})
    data = data.reindex(data["Effet"].abs().sort_values(ascending=False).index)
    # Texte préparé ici pour ne pas afficher « −0,00 »
    data["Texte"] = [f"{v:+.2f}".replace(".", ",").replace("-", "−") if abs(v) >= 0.005 else "0"
                     for v in data["Effet"]]
    limit = max(1.0, float(data["Effet"].abs().max())) * 1.25
    base = alt.Chart(data).encode(
        y=alt.Y("Groupe:N", sort=None, title=None),
        x=alt.X("Effet:Q", title="Effet sur le niveau de prix",
                scale=alt.Scale(domain=[-limit, limit], nice=False),
                axis=alt.Axis(format=".1f", tickCount=5)),
        tooltip=["Groupe", alt.Tooltip("Effet:Q", format="+.2f")])
    bars = base.mark_bar(size=18, cornerRadiusEnd=4).encode(
        color=alt.condition("datum.Effet > 0", alt.value("#dc3c3d"), alt.value("#257de0")))
    up = base.transform_filter("datum.Effet >= 0").mark_text(align="left", dx=5, color=INK).encode(
        text="Texte:N")
    down = base.transform_filter("datum.Effet < 0").mark_text(align="right", dx=-5, color=INK).encode(
        text="Texte:N")
    return _style(bars + up + down, 270)

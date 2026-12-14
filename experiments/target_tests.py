"""Quelles caractéristiques du logement sont liées à sa classe de prix ?

Les tests de M1 portent sur le prix. Ceux-ci portent sur la cible. Le prix, la surface et le code
postal sont écartés : ils définissent la classe, donc un test ne ferait que retrouver la règle de M2.
Toutes les autres entrées du modèle sont testées, sans sélection.

    python experiments/target_tests.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "complements"))

from housing.config import (CLASS_COLORS, CLASS_NAMES, GRID, INK, LABELED_CSV,  # noqa: E402
                            MUTED, SERIES_BLUE)

RESULTS = Path(__file__).resolve().parent / "results"
ALPHA = 0.05
MIN_RENOVATED = 5  # en dessous, un test par code postal n'a presque aucune chance de conclure

YES_NO = {"waterfront": "Bord de l'eau", "renovated": "Rénové", "basement": "Sous-sol"}
ORDERED = {"view": "Note de la vue", "condition": "État général", "grade": "Note de construction",
           "bathrooms": "Salles de bain", "bedrooms": "Chambres", "floors": "Étages"}
CONTINUOUS = {"yr_built": "Année de construction", "sqft_lot": "Surface du terrain"}

# Repères de Cohen : à partir de quelle valeur l'effet est faible, moyen, fort
EFFECT_SCALE = {"V de Cramér": (0.1, 0.3, 0.5), "tau-b de Kendall": (0.1, 0.3, 0.5),
                "epsilon²": (0.01, 0.06, 0.14)}


def load_houses() -> pd.DataFrame:
    """Logements étiquetés par M2, avec la présence d'un sous-sol en oui/non."""
    houses = pd.read_csv(LABELED_CSV, dtype={"zipcode": str})
    return houses.assign(basement=(houses["sqft_basement"] > 0).astype(int))


def holm(p_values) -> np.ndarray:
    """Valeurs p corrigées par la méthode de Holm (risque d'au moins une fausse alerte)."""
    p = np.asarray(p_values, dtype=float)
    order = np.argsort(p)
    corrected = np.maximum.accumulate((len(p) - np.arange(len(p))) * p[order]).clip(max=1)
    result = np.empty_like(corrected)
    result[order] = corrected
    return result


def benjamini_hochberg(p_values) -> np.ndarray:
    """Valeurs p corrigées par Benjamini-Hochberg (part de fausses alertes parmi les découvertes)."""
    return stats.false_discovery_control(p_values, method="bh")


def effect_reading(name: str, value: float) -> str:
    """Traduit une taille d'effet en mots."""
    rank = int(np.searchsorted(EFFECT_SCALE[name], abs(value), side="right"))
    return ("négligeable", "faible", "moyen", "fort")[rank]


def chi2_test(houses: pd.DataFrame, column: str) -> dict:
    """Indépendance entre une variable oui/non et la classe, avec l'effectif attendu minimal."""
    table = pd.crosstab(houses[column], houses["price_category"])
    result = stats.chi2_contingency(table)
    smallest_side = min(table.shape) - 1
    return {"test": "Khi-deux", "statistique": result.statistic, "p": result.pvalue,
            "mesure": "V de Cramér",
            "effet": np.sqrt(result.statistic / len(houses) / smallest_side),
            "attendu_min": result.expected_freq.min()}


def kendall_test(houses: pd.DataFrame, column: str) -> dict:
    """Association entre deux variables ordonnées qui ont beaucoup d'ex æquo."""
    result = stats.kendalltau(houses[column], houses["price_category"], variant="b")
    return {"test": "Kendall", "statistique": result.statistic, "p": result.pvalue,
            "mesure": "tau-b de Kendall", "effet": result.statistic}


def kruskal_test(houses: pd.DataFrame, column: str) -> dict:
    """Comparaison des rangs d'une variable continue entre les quatre classes."""
    groups = [group.to_numpy() for _, group in houses.groupby("price_category")[column]]
    result = stats.kruskal(*groups)
    k, n = len(groups), len(houses)
    return {"test": "Kruskal-Wallis", "statistique": result.statistic, "p": result.pvalue,
            "mesure": "epsilon²", "effet": (result.statistic - k + 1) / (n - k)}


def association_table(houses: pd.DataFrame) -> pd.DataFrame:
    """Onze tests d'association avec la classe, corrigés ensemble."""
    rows = [{"variable": label, **test(houses, column)}
            for labels, test in ((YES_NO, chi2_test), (ORDERED, kendall_test),
                                 (CONTINUOUS, kruskal_test))
            for column, label in labels.items()]
    table = pd.DataFrame(rows).set_index("variable")
    table["p_holm"], table["p_bh"] = holm(table["p"]), benjamini_hochberg(table["p"])
    table["lecture"] = [effect_reading(m, e) for m, e in zip(table["mesure"], table["effet"])]
    return table


def class_shares(houses: pd.DataFrame, column: str) -> pd.DataFrame:
    """Répartition des classes, en pourcentage, pour chaque valeur de la variable."""
    shares = pd.crosstab(houses[column], houses["price_category"], normalize="index") * 100
    return shares.rename(index={0: "Non", 1: "Oui"}, columns=CLASS_NAMES)


def adjusted_residuals(houses: pd.DataFrame, column: str) -> pd.DataFrame:
    """Résidus ajustés : écart à l'indépendance, case par case, en écarts-types."""
    table = pd.crosstab(houses[column], houses["price_category"])
    expected = stats.contingency.expected_freq(table)
    n = table.to_numpy().sum()
    row_share = table.sum(axis=1).to_numpy()[:, None] / n
    column_share = table.sum(axis=0).to_numpy()[None, :] / n
    residuals = (table - expected) / np.sqrt(expected * (1 - row_share) * (1 - column_share))
    return residuals.rename(index={0: "Non", 1: "Oui"}, columns=CLASS_NAMES)


def renovation_by_zipcode(houses: pd.DataFrame) -> pd.DataFrame:
    """Dans chaque code postal : un logement rénové est-il plus souvent jugé trop cher ?

    Test exact de Fisher, car la plupart des tableaux ont un effectif attendu inférieur à 5.
    """
    rows = []
    for zipcode, group in houses.groupby("zipcode"):
        table = (pd.crosstab(group["renovated"], group["price_category"] >= 2)
                 .reindex(index=[0, 1], columns=[False, True], fill_value=0).to_numpy())
        renovated = int(table[1].sum())
        if renovated < MIN_RENOVATED:
            continue
        odds_ratio, p = stats.fisher_exact(table)
        rows.append({"zipcode": zipcode, "renoves": renovated,
                     "trop_chers_renoves": table[1, 1] / renovated,
                     "trop_chers_autres": table[0, 1] / table[0].sum(),
                     "rapport_cotes": odds_ratio, "p": p,
                     "attendu_min": stats.contingency.expected_freq(table).min()})
    result = pd.DataFrame(rows).sort_values("p", ignore_index=True)
    result["p_holm"], result["p_bh"] = holm(result["p"]), benjamini_hochberg(result["p"])
    return result


def format_p(p: float) -> str:
    """Valeur p lisible ; l'ordinateur arrondit à zéro en dessous de 1e-300 environ."""
    if p < 1e-300:
        return "< 1e-300"
    return f"{p:.1e}" if p < 0.001 else f"{p:.3f}"


def plot_class_shares(houses: pd.DataFrame):
    """Répartition des quatre classes selon les trois caractéristiques oui/non."""
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(8.5, 4.2))
    position, ticks, names = 0.0, [], []
    for column, label in YES_NO.items():
        shares = class_shares(houses, column)
        for answer in ("Oui", "Non"):
            left = 0.0
            for code, value in enumerate(shares.loc[answer]):
                ax.barh(position, value, 0.78, left=left, color=CLASS_COLORS[code],
                        edgecolor="white", lw=1.5)
                if value >= 7:
                    ax.text(left + value / 2, position, f"{value:.0f} %", ha="center",
                            va="center", fontsize=9.5, color=INK)
                left += value
            count = int((houses[column] == (answer == "Oui")).sum())
            ticks.append(position)
            names.append(f"{label} : {answer.lower()} ({count:,})".replace(",", " "))
            position += 0.9
        position += 0.5
    ax.set_yticks(ticks, names, color=INK)
    ax.invert_yaxis()
    ax.set_xlim(0, 100)
    ax.set_xlabel("Part des logements (%)", color=MUTED)
    ax.spines[:].set_visible(False)
    ax.tick_params(length=0, labelcolor=INK)
    handles = [plt.Rectangle((0, 0), 1, 1, color=CLASS_COLORS[code]) for code in CLASS_NAMES]
    ax.legend(handles, CLASS_NAMES.values(), ncols=4, frameon=False, fontsize=9,
              loc="lower center", bbox_to_anchor=(0.4, 1.0), columnspacing=1.2, handlelength=1)
    fig.tight_layout()
    return fig


def plot_correction(result: pd.DataFrame, shown: int = 24):
    """Valeurs p par code postal, triées, avec les seuils sans et avec correction."""
    import matplotlib.pyplot as plt

    m, rank = len(result), np.arange(1, len(result) + 1)
    fig, ax = plt.subplots(figsize=(8.5, 4.4))
    for threshold, color, style, label in (
            (np.full(m, ALPHA), MUTED, ":", "Sans correction"),
            (ALPHA * rank / m, SERIES_BLUE, "-", "Benjamini-Hochberg"),
            (ALPHA / (m - rank + 1), "#ec4647", "--", "Holm")):
        ax.plot(rank[:shown], threshold[:shown], color=color, ls=style, lw=2)
        ax.annotate(label, (shown, threshold[shown - 1]), (8, 0), textcoords="offset points",
                    va="center", color=INK, fontsize=10)
    kept = (result["p_bh"] < ALPHA).to_numpy()[:shown]
    p = result["p"].to_numpy()[:shown]
    ax.scatter(rank[:shown][kept], p[kept], s=55, color=SERIES_BLUE, zorder=3,
               edgecolor="white", label="Retenu par Benjamini-Hochberg")
    ax.scatter(rank[:shown][~kept], p[~kept], s=45, facecolor="white", edgecolor=MUTED, lw=1.5,
               zorder=3, label="Non retenu")
    ax.set_yscale("log")
    ax.yaxis.set_major_formatter(lambda value, _: f"{value:g}".replace(".", ","))
    ax.set_xlim(0, shown + 0.5)
    ax.set_xlabel("Codes postaux, de la plus petite à la plus grande valeur p", color=MUTED)
    ax.set_ylabel("Valeur p (échelle logarithmique)", color=MUTED)
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines[["left", "bottom"]].set_color("#c2c2c2")
    ax.tick_params(colors=MUTED)
    ax.legend(frameon=False, loc="upper left", fontsize=9.5)
    fig.tight_layout()
    return fig


def main() -> None:
    houses = load_houses()
    table, zipcodes = association_table(houses), renovation_by_zipcode(houses)
    table.to_csv(RESULTS / "target_association.csv", float_format="%.6g")
    zipcodes.to_csv(RESULTS / "renovation_by_zipcode.csv", index=False, float_format="%.6g")
    print(table[["test", "effet", "lecture"]].round(3).to_string())
    print(f"\nRénovation, {len(zipcodes)} codes postaux : "
          f"{(zipcodes['p'] < ALPHA).sum()} résultats sans correction, "
          f"{(zipcodes['p_bh'] < ALPHA).sum()} avec Benjamini-Hochberg, "
          f"{(zipcodes['p_holm'] < ALPHA).sum()} avec Holm")


if __name__ == "__main__":
    matplotlib.use("Agg")
    main()

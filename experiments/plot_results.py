"""Trace les figures des experiences complementaires a partir de leurs fichiers CSV.

    python experiments/plot_results.py
"""
from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from pathlib import Path  # noqa: E402

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"
FIGURES = HERE.parent / "docs" / "figures"
BLUE, ORANGE, AQUA, INK, MUTED = "#257de0", "#f47230", "#00b894", "#191919", "#666666"


def _clean(ax) -> None:
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines[["left", "bottom"]].set_color("#c2c2c2")
    ax.grid(axis="y", color="#e7e7e7", lw=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(colors=MUTED)
    ax.yaxis.set_major_formatter(lambda value, _: f"{value:.2f}".replace(".", ","))


def _fr(value: float) -> str:
    return f"{value:.3f}".replace(".", ",")


def plot_zipcodes():
    """F1 macro sur des codes postaux connus et inconnus."""
    data = pd.read_csv(RESULTS / "grouped_zipcode_summary.csv")
    names = {"SVM": "SVM (RBF)", "Arbre elague": "Arbre élagué", "Zero-R": "Zero-R"}
    fig, ax = plt.subplots(figsize=(7, 3.8))
    for k, (protocol, color) in enumerate([("codes postaux connus", BLUE),
                                           ("codes postaux inconnus", ORANGE)]):
        rows = data[data["protocole"] == protocol].set_index("modele").loc[list(names)]
        x = [i + (k - 0.5) * 0.37 for i in range(3)]
        ax.bar(x, rows["f1_macro_mean"], 0.35, color=color, label=protocol.capitalize(),
               yerr=rows["f1_macro_std"], error_kw={"ecolor": INK, "lw": 1, "capsize": 3})
        for xi, mean, std in zip(x, rows["f1_macro_mean"], rows["f1_macro_std"]):
            ax.text(xi, mean + std + 0.02, _fr(mean), ha="center", color=INK, fontsize=10)
    ax.set_xticks(range(3), list(names.values()), fontsize=11, color=INK)
    ax.set_ylabel("F1 macro (moyenne de 5 plis)", color=MUTED)
    ax.set_ylim(0, 1)
    ax.legend(frameon=False, loc="upper right")
    _clean(ax)
    fig.tight_layout()
    return fig


def plot_svm_grid():
    """F1 macro en validation croisee selon C et gamma, au-dela de la grille de M4."""
    data = pd.read_csv(RESULTS / "svm_extended_grid.csv")
    fig, ax = plt.subplots(figsize=(7, 3.8))
    for gamma, color in [(0.003, AQUA), (0.01, BLUE), (0.03, ORANGE)]:
        rows = data[data["gamma"] == gamma].sort_values("C")
        ax.errorbar(rows["C"], rows["cv_f1_mean"], yerr=rows["cv_f1_std"], color=color, lw=2,
                    marker="o", ms=7, capsize=3, label=f"γ = {gamma}".replace(".", ","))
    chosen = data[(data["C"] == 100) & (data["gamma"] == 0.01)].iloc[0]
    best = data.loc[data["cv_f1_mean"].idxmax()]
    for row, text, align in [(chosen, "retenu par M4", "left"), (best, "meilleur réglage", "center")]:
        ax.annotate(f"{text}\n{_fr(row['cv_f1_mean'])}", (row["C"], row["cv_f1_mean"]),
                    (0, 22), textcoords="offset points", color=INK, ha=align, va="bottom",
                    fontsize=10)
    ax.set_xscale("log")
    ax.set_xticks([100, 300, 1000, 3000], ["100", "300", "1 000", "3 000"])
    ax.minorticks_off()
    ax.set_ylim(0.72, 0.86)
    ax.set_xlabel("C (échelle logarithmique)", color=MUTED)
    ax.set_ylabel("F1 macro (5 plis)", color=MUTED)
    ax.legend(frameon=False, loc="lower right")
    _clean(ax)
    fig.tight_layout()
    return fig


if __name__ == "__main__":
    FIGURES.mkdir(parents=True, exist_ok=True)
    for name, plot in [("codes_postaux_inconnus", plot_zipcodes), ("svm_grille_etendue", plot_svm_grid)]:
        plot().savefig(FIGURES / f"{name}.png", dpi=180)
        print(f"docs/figures/{name}.png")

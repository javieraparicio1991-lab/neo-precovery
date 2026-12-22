"""Paso 5 (opcional): gráfico de las ventanas del paso 2 respecto al descubrimiento.

Cada barra es un periodo en que el asteroide era lo bastante brillante y su posición
prevista lo bastante precisa para buscarlo en archivos. Necesita matplotlib.

Uso: python 05_grafico_ventanas.py <carpeta_data> <salida.png> [n_objetos]
"""
import sys
from pathlib import Path

import matplotlib
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ANTES, DESPUES = "#257de0", "#f47230"
TINTA, TINTA2, REJILLA = "#191919", "#666666", "#e6e6e6"
MAX_DIAS = 130


def main(data: Path, salida: Path, n: int):
    v = pd.read_csv(data / "ventanas_precovery.csv")
    v["t0"] = pd.to_datetime(v.arco_obs.str.split("..", regex=False).str[0])
    v["a"] = (pd.to_datetime(v.desde) - v.t0).dt.days
    v["b"] = (pd.to_datetime(v.hasta) - v.t0).dt.days + 1
    fuera = v[(v.b < -MAX_DIAS) | (v.a > MAX_DIAS)]
    v = v.drop(fuera.index)
    orden = v.groupby("des").ps_cum.max().sort_values(ascending=False).head(n).index
    v = v[v.des.isin(orden)]

    fig, ax = plt.subplots(figsize=(9, 0.34 * len(orden) + 1.9), dpi=160)
    for i, des in enumerate(orden):
        for _, w in v[v.des == des].iterrows():
            ax.barh(i, w.b - w.a, left=w.a, height=0.5,
                    color=ANTES if w.b <= 0 else DESPUES)
    ax.axvline(0, color=TINTA, lw=1)
    ax.set_yticks(range(len(orden)), orden, color=TINTA, fontsize=9)
    ax.set_ylim(len(orden) - 0.4, -0.6)
    ax.set_xlim(-MAX_DIAS, MAX_DIAS)
    ax.set_xlabel("Days from discovery", color=TINTA2, fontsize=9)
    ax.tick_params(axis="x", colors=TINTA2, labelsize=9, length=0)
    ax.tick_params(axis="y", length=0)
    ax.grid(axis="x", color=REJILLA, lw=0.8)
    ax.set_axisbelow(True)
    for s in ax.spines.values():
        s.set_visible(False)
    fig.suptitle("When could each asteroid have been photographed?",
                 x=0.02, ha="left", color=TINTA, fontsize=13, fontweight="bold")
    marcas = [plt.Rectangle((0, 0), 1, 1, color=c) for c in (ANTES, DESPUES)]
    ax.legend(marcas, ["Before discovery", "After discovery"], loc="lower left",
              bbox_to_anchor=(0, 1.0), ncol=2, frameon=False, fontsize=9,
              labelcolor=TINTA2, handlelength=1, handleheight=1, borderaxespad=0.2)
    fig.tight_layout()
    fig.savefig(salida, facecolor="white")
    print(f"{len(orden)} objetos, {len(v)} ventanas -> {salida}")
    if len(fuera):
        print(f"Fuera del gráfico (a más de {MAX_DIAS} días): {', '.join(fuera.des.unique())}")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]) if len(sys.argv) > 3 else 15)

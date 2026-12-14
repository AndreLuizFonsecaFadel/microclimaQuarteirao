#!/usr/bin/env python3
"""Grafico da temperatura do ar de todas as zonas termicas de uma rodada.

Uma grade de paineis (um por casa), todas as zonas, serie indexada pelo ID
D101 (zona:<casa>/<nivel>/<ponto>), nunca pelo indice da zona.

Uso: grafico_temperaturas_zonas.py <rodada> <saida_dir>
Saidas (workspace, nao versionadas): zonas_todas.png, zonas_todas.csv,
zonas_resumo.csv
"""
import csv
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from extrai_temperaturas_sotao import grade, le_series, resumo  # noqa: E402


def casa_de(id_d101):
    return id_d101.split("/")[0].split(":")[1].upper()


def main():
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    rodada, saida = sys.argv[1], sys.argv[2]
    os.makedirs(saida, exist_ok=True)
    series = le_series(rodada)
    t = grade(series)
    interp = {k: np.interp(t, s[:, 0], s[:, 1]) for k, s in series.items()}
    ids = sorted(interp)

    with open(os.path.join(saida, "zonas_todas.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["tempo_s"] + ids)
        for i, ti in enumerate(t):
            w.writerow(["%.1f" % ti] + ["%.4f" % interp[k][i] for k in ids])

    with open(os.path.join(saida, "zonas_resumo.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "min_C", "t_min_s", "media_C", "max_C", "t_max_s"])
        for k in ids:
            r = resumo(t, interp[k])
            w.writerow([k, "%.3f" % r["min_C"], "%.0f" % r["t_min_s"],
                        "%.3f" % r["media_C"], "%.3f" % r["max_C"],
                        "%.0f" % r["t_max_s"]])

    casas = sorted({casa_de(k) for k in ids})
    fig, eixos = plt.subplots(len(casas), 1, figsize=(10, 3.2 * len(casas)),
                              sharex=True)
    eixos = np.atleast_1d(eixos)
    ymin = min(v.min() for v in interp.values()) - 1
    ymax = max(v.max() for v in interp.values()) + 1
    for ax, casa in zip(eixos, casas):
        for k in (k for k in ids if casa_de(k) == casa):
            rotulo = k.split(":", 1)[1].split("/", 1)[1]
            sotao = "sotao" in k
            ax.plot(t / 3600.0, interp[k], label=rotulo,
                    lw=2.4 if sotao else 1.3, ls="-" if sotao else "--",
                    color="k" if sotao else None)
        ax.set_ylim(ymin, ymax)
        ax.set_ylabel("T ar (C)")
        ax.set_title("Casa " + casa, loc="left", fontsize=10)
        ax.grid(alpha=0.3)
        ax.legend(fontsize=7, ncol=3, loc="upper right")
    eixos[-1].set_xlabel("tempo transiente (h)")
    fig.tight_layout()
    fig.savefig(os.path.join(saida, "zonas_todas.png"), dpi=130)
    print("zonas:", len(ids), "casas:", casas, "->", saida)


if __name__ == "__main__":
    main()

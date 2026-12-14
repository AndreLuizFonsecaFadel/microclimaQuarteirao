#!/usr/bin/env python3
"""Temperatura da face do solo (calcada, rua-asfalto, terreno-grama) por rodada.

Le a casa `solo` das trocas de cada rodada e traça a face externa (a que recebe
sol e troca com o ar da CFD) da superficie `piso_terreno` de cada zona do solo,
indexada pelo ID D101 (zona:solo/<tipo>/unico). Varias rodadas sao sobrepostas
para comparar, por tempo fisico, o efeito de um parametro.

Uso: grafico_temperaturas_solo.py <saida_dir> <rotulo>=<rodada> [...]
Saidas (workspace, nao versionadas): solo_superficie.png, solo_superficie.csv
"""
import csv
import glob
import json
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

PASSO_GRADE_S = 288.0
TIPOS = ("calcada", "rua-asfalto", "terreno-grama")


def le_solo(rodada):
    series = {}
    arquivos = sorted(glob.glob(os.path.join(rodada, "termica_trocas", "troca_*.json")))
    if not arquivos:
        raise SystemExit("sem termica_trocas em " + rodada)
    for arquivo in arquivos:
        with open(arquivo) as f:
            dados = json.load(f)
        t = dados["tempo_transiente_s"]
        for casa in dados["casas"]:
            if casa["nome"] != "solo":
                continue
            for zona in casa["zonas"]:
                tipo = zona["nome"].split("__")[2]
                for sup in zona["superficies"]:
                    T = sup.get("temperatura_face_externa_K")
                    if T is not None:
                        series.setdefault(tipo, []).append((t, T - 273.15))
    return {k: np.array(sorted(v)) for k, v in series.items()}


def main():
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    saida = sys.argv[1]
    rodadas = [a.split("=", 1) for a in sys.argv[2:]]
    os.makedirs(saida, exist_ok=True)
    dados = {rot: le_solo(rod) for rot, rod in rodadas}
    fim = min(s[-1, 0] for d in dados.values() for s in d.values())
    t = np.arange(0.0, fim + 1e-9, PASSO_GRADE_S)

    fig, eixos = plt.subplots(1, len(TIPOS), figsize=(5 * len(TIPOS), 4), sharey=True)
    linhas = []
    for ax, tipo in zip(eixos, TIPOS):
        for rot, d in dados.items():
            y = np.interp(t, d[tipo][:, 0], d[tipo][:, 1])
            ax.plot(t / 3600.0, y, label=rot)
            linhas.append((rot, "zona:solo/{}/unico".format(tipo), y))
        ax.set_title("zona:solo/{}/unico".format(tipo))
        ax.set_xlabel("tempo transiente [h]")
        ax.grid(alpha=0.3)
    eixos[0].set_ylabel("T da face externa [C]")
    eixos[0].legend()
    fig.tight_layout()
    fig.savefig(os.path.join(saida, "solo_superficie.png"), dpi=130)

    with open(os.path.join(saida, "solo_superficie.csv"), "w") as f:
        w = csv.writer(f)
        w.writerow(["rodada", "id", "pico_C", "t_pico_s", "media_C"])
        for rot, id_, y in linhas:
            w.writerow([rot, id_, "%.3f" % y.max(), "%.0f" % t[int(np.argmax(y))],
                        "%.3f" % y.mean()])
    print(os.path.join(saida, "solo_superficie.png"))


if __name__ == "__main__":
    main()

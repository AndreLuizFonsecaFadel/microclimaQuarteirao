#!/usr/bin/env python3
"""Compara perfis E0a medidos entre 40 e 60 s."""
import argparse
import csv
import os
import re
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator
import numpy as np

from preparar_e0a_topo_sst import ALTURAS, POSICOES


def le_campo(caso, campo):
    caminho = os.path.join(caso, "postProcessing", "perfis", "0", campo)
    tempos, valores = [], []
    with open(caminho) as arquivo:
        for linha in arquivo:
            if not linha.strip() or linha.lstrip().startswith("#"):
                continue
            tempos.append(float(linha.split()[0]))
            if campo == "U":
                vetores = re.findall(r"\(([^()]*)\)", linha)
                dados = [np.linalg.norm([float(v) for v in vetor.split()])
                         for vetor in vetores]
            else:
                dados = [float(v) for v in linha.split()[1:]]
            if len(dados) != len(ALTURAS) * len(POSICOES):
                raise ValueError("{}: numero inesperado de valores".format(caminho))
            valores.append(dados)
    tempos, valores = np.asarray(tempos), np.asarray(valores)
    if len(tempos) < 2 or not np.all(np.diff(tempos) > 0):
        raise ValueError("{}: tempos ausentes ou nao crescentes".format(caminho))
    if not np.all(np.isfinite(valores)):
        raise ValueError("{}: valores nao finitos".format(caminho))
    return tempos, valores


def media_janela(tempos, valores, inicio=40.0, fim=60.0):
    if tempos[0] > inicio or tempos[-1] < fim:
        raise ValueError("amostras nao cobrem [{}, {}] s".format(inicio, fim))
    interiores = (tempos > inicio) & (tempos < fim)
    grade = np.concatenate(([inicio], tempos[interiores], [fim]))
    medias, finais = [], []
    for coluna in valores.T:
        amostras = np.interp(grade, tempos, coluna)
        medias.append(np.trapz(amostras, grade) / (fim - inicio))
        finais.append(amostras[-1])
    return np.asarray(medias), np.asarray(finais)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--saida", required=True)
    parser.add_argument("casos", nargs="+")
    args = parser.parse_args()
    campos = ("U", "k", "omega", "nut")
    resultados = []
    for caso in args.casos:
        dados = {}
        for campo in campos:
            tempos, valores = le_campo(caso, campo)
            dados[campo] = media_janela(tempos, valores)
        resultados.append((os.path.basename(os.path.normpath(caso)), dados))

    os.makedirs(args.saida, exist_ok=True)
    csv_path = os.path.join(args.saida, "perfis_40a60.csv")
    with open(csv_path, "w", newline="") as arquivo:
        escritor = csv.writer(arquivo)
        escritor.writerow(("caso", "y_m", "z_m", "campo", "media_40a60", "valor_60"))
        for nome, dados in resultados:
            for campo in campos:
                medias, finais = dados[campo]
                for i, y in enumerate(POSICOES):
                    for j, z in enumerate(ALTURAS):
                        idx = i * len(ALTURAS) + j
                        escritor.writerow((nome, y, z, campo, medias[idx], finais[idx]))

    fig, eixos = plt.subplots(1, 3, figsize=(13, 6), sharey=True)
    cores = ("tab:blue", "tab:orange", "tab:green")
    estilos = ("-", "--", ":", "-.")
    if len(resultados) > len(estilos):
        raise ValueError("maximo de quatro casos no grafico")
    for ic, (nome, dados) in enumerate(resultados):
        for eixo, campo, titulo in zip(
                eixos, ("U", "k", "omega"),
                ("|U| (m/s)", "k (m²/s²)", "omega (1/s)")):
            for i, y in enumerate(POSICOES):
                ini = i * len(ALTURAS)
                eixo.plot(dados[campo][0][ini:ini + len(ALTURAS)], ALTURAS,
                          color=cores[i], linestyle=estilos[ic],
                          label="{}; y={} m".format(nome, y))
            eixo.set_xlabel(titulo)
            eixo.grid(True, alpha=0.3)
            eixo.xaxis.set_major_locator(MaxNLocator(nbins=5))
    eixos[0].set_ylabel("altura z (m)")
    handles, labels = eixos[-1].get_legend_handles_labels()
    fig.legend(handles, labels, fontsize="x-small", loc="lower center",
               bbox_to_anchor=(0.5, 0.04), ncol=3)
    fig.text(0.5, 0.012, "y = 80 m: amostra a z = 1,5 m sensivel a interpolacao",
             ha="center", fontsize=9, color="darkred")
    fig.suptitle("E0a SST: perfis medios ponderados no tempo, 40 a 60 s")
    fig.tight_layout(rect=(0, 0.14, 1, 0.94))
    png = os.path.join(args.saida, "perfis_40a60.png")
    fig.savefig(png, dpi=160)
    plt.close(fig)

    for nome, dados in resultados:
        print(nome)
        medias, finais = dados["U"]
        for z in (1.5, 10.5):
            j = ALTURAS.index(z)
            for rotulo, valores in (("media40a60", medias), ("t60", finais)):
                montante = valores[j]
                centro = valores[len(ALTURAS) + j]
                jusante = valores[2 * len(ALTURAS) + j]
                print("  z={} {}: centro/montante={:.6f}, jusante/montante={:.6f}"
                      .format(z, rotulo, centro / montante, jusante / montante))
    print("csv={}\npng={}".format(csv_path, png))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as erro:
        sys.exit("ERRO: {}".format(erro))

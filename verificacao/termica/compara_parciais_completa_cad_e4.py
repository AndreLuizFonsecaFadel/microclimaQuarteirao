#!/usr/bin/env python3
"""Compara D93 de 24 h com duas rodadas CAD ainda parciais por tempo fisico.

As medias de casa sao medias aritmeticas das zonas internas; nao sao medias
por volume.  A comparacao e diagnostica: D93 e as rodadas CAD nao possuem a
mesma malha/geometria, logo os graficos nao validam a fisica nem a malha.
"""
from __future__ import print_function

import argparse
import csv
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from analisa_parcial_cad_e4 import Serie


ROTULOS = [("D93_24h", "D93 (24 h completo)", "-"),
           ("snappy", "CAD snappy (parcial)", "--"),
           ("gmsh", "CAD Gmsh (parcial)", ":")]


def escreve_csv(caminho, cabecalho, linhas):
    with open(caminho, "w") as arquivo:
        writer = csv.writer(arquivo)
        writer.writerow(cabecalho)
        writer.writerows(linhas)


def pontos(casa, zona, dados):
    return [item for item in dados if item["casa"] == casa and
            (zona is None or item["zona"] == zona)]


def grafico_casas(saida, casas, dados):
    figura, eixos = plt.subplots(2, 2, figsize=(14, 9), sharex=True)
    for casa, eixo in zip(casas, eixos.flat):
        for chave, rotulo, estilo in ROTULOS:
            ps = pontos(casa, None, dados)
            eixo.plot([p["tempo_s"] / 3600.0 for p in ps],
                      [p[chave + "_media_K"] for p in ps], estilo, label=rotulo)
        eixo.set_title("Casa " + casa)
        eixo.set_ylabel("media aritmetica das zonas (K)")
        eixo.grid(True)
        eixo.legend(fontsize=8)
    for eixo in eixos[1, :]:
        eixo.set_xlabel("tempo fisico (h)")
    figura.suptitle("Temperatura interna media por casa: D93 completo x CAD parcial")
    figura.tight_layout(rect=[0, 0, 1, 0.96])
    figura.savefig(os.path.join(saida, "casas_D93_vs_parciais.png"), dpi=160)
    plt.close(figura)


def grafico_zonas(saida, casas, dados):
    figura, eixos = plt.subplots(2, 2, figsize=(14, 9), sharex=True)
    for casa, eixo in zip(casas, eixos.flat):
        zonas = sorted(set(p["zona"] for p in pontos(casa, None, dados)))
        for zona in zonas:
            ps = pontos(casa, zona, dados)
            cor = None
            for chave, rotulo, estilo in ROTULOS:
                linha = eixo.plot([p["tempo_s"] / 3600.0 for p in ps],
                                  [p[chave + "_K"] for p in ps], estilo,
                                  color=cor, label=zona if chave == "D93_24h" else None)
                if cor is None:
                    cor = linha[0].get_color()
        eixo.set_title("Casa " + casa)
        eixo.set_ylabel("T interna por zona (K)")
        eixo.grid(True)
        eixo.legend(fontsize=7, ncol=2, title="cor: zona")
    for eixo in eixos[1, :]:
        eixo.set_xlabel("tempo fisico (h)")
    figura.suptitle("Por zona: solida D93, tracejada snappy, pontilhada Gmsh")
    figura.tight_layout(rect=[0, 0, 1, 0.96])
    figura.savefig(os.path.join(saida, "zonas_D93_vs_parciais.png"), dpi=160)
    plt.close(figura)


def grafico_diferencas(saida, casas, dados):
    figura, eixos = plt.subplots(2, 2, figsize=(14, 9), sharex=True)
    for casa, eixo in zip(casas, eixos.flat):
        ps = pontos(casa, None, dados)
        horas = [p["tempo_s"] / 3600.0 for p in ps]
        eixo.plot(horas, [p["snappy_menos_D93_K"] for p in ps], "--", label="snappy - D93")
        eixo.plot(horas, [p["gmsh_menos_D93_K"] for p in ps], ":", label="Gmsh - D93")
        eixo.axhline(0.0, color="black", linewidth=0.7)
        eixo.set_title("Casa " + casa)
        eixo.set_ylabel("diferenca de media (K)")
        eixo.grid(True)
        eixo.legend(fontsize=8)
    for eixo in eixos[1, :]:
        eixo.set_xlabel("tempo fisico (h)")
    figura.suptitle("Diferenca de temperatura media por casa contra D93")
    figura.tight_layout(rect=[0, 0, 1, 0.96])
    figura.savefig(os.path.join(saida, "diferencas_casas_vs_D93.png"), dpi=160)
    plt.close(figura)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("d93")
    parser.add_argument("snappy")
    parser.add_argument("gmsh")
    parser.add_argument("saida")
    parser.add_argument("--fim-seguro", type=float, required=True)
    parser.add_argument("--intervalo", type=float, default=288.0)
    args = parser.parse_args()
    os.makedirs(args.saida, exist_ok=True)
    series = {"D93_24h": Serie(args.d93), "snappy": Serie(args.snappy),
              "gmsh": Serie(args.gmsh)}
    zonas = []
    casas = set()
    for indice in range(1, int(args.fim_seguro // args.intervalo) + 1):
        tempo = indice * args.intervalo
        valores = dict((chave, serie.em(tempo)) for chave, serie in series.items())
        chaves = set(valores["D93_24h"])
        if any(set(valor) != chaves for valor in valores.values()):
            raise ValueError("IDs de zona distintos em %.12g s" % tempo)
        for casa, zona in sorted(chaves):
            casas.add(casa)
            zonas.append({"tempo_s": tempo, "casa": casa, "zona": zona,
                          "D93_24h_K": valores["D93_24h"][(casa, zona)],
                          "snappy_K": valores["snappy"][(casa, zona)],
                          "gmsh_K": valores["gmsh"][(casa, zona)]})
    casas = sorted(casas)
    casas_linhas = []
    for tempo in sorted(set(z["tempo_s"] for z in zonas)):
        for casa in casas:
            ps = [z for z in zonas if z["tempo_s"] == tempo and z["casa"] == casa]
            linha = {"tempo_s": tempo, "casa": casa}
            for chave, rotulo, estilo in ROTULOS:
                linha[chave + "_media_K"] = sum(p[chave + "_K"] for p in ps) / len(ps)
            linha["snappy_menos_D93_K"] = (linha["snappy_media_K"] -
                                             linha["D93_24h_media_K"])
            linha["gmsh_menos_D93_K"] = (linha["gmsh_media_K"] -
                                           linha["D93_24h_media_K"])
            casas_linhas.append(linha)
    escreve_csv(os.path.join(args.saida, "zonas_D93_vs_parciais.csv"),
                ["tempo_s", "casa", "zona", "D93_24h_K", "snappy_K", "gmsh_K"],
                [[z["tempo_s"], z["casa"], z["zona"], z["D93_24h_K"], z["snappy_K"], z["gmsh_K"]]
                 for z in zonas])
    escreve_csv(os.path.join(args.saida, "casas_D93_vs_parciais.csv"),
                ["tempo_s", "casa", "D93_24h_media_K", "snappy_media_K", "gmsh_media_K",
                 "snappy_menos_D93_K", "gmsh_menos_D93_K"],
                [[z["tempo_s"], z["casa"], z["D93_24h_media_K"], z["snappy_media_K"],
                  z["gmsh_media_K"], z["snappy_menos_D93_K"], z["gmsh_menos_D93_K"]]
                 for z in casas_linhas])
    resumo = {"referencia": args.d93, "parciais": {"snappy": args.snappy, "gmsh": args.gmsh},
              "fim_seguro_s": args.fim_seguro, "intervalo_s": args.intervalo,
              "casas": len(casas), "zonas": len(set((z["casa"], z["zona"]) for z in zonas)),
              "nota": "medias de casa sao aritmeticas; comparacao diagnostica, nao validacao"}
    with open(os.path.join(args.saida, "resumo_D93_vs_parciais.json"), "w") as arquivo:
        json.dump(resumo, arquivo, indent=2, sort_keys=True)
        arquivo.write("\n")
    grafico_casas(args.saida, casas, casas_linhas)
    grafico_zonas(args.saida, casas, zonas)
    grafico_diferencas(args.saida, casas, casas_linhas)
    print(json.dumps(resumo, sort_keys=True))


if __name__ == "__main__":
    main()

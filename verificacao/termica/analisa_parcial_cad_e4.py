#!/usr/bin/env python3
"""Compara temperaturas das 20 zonas em tempos fisicos seguros.

Le os JSON imutaveis de ``termica_trocas`` de duas rodadas em andamento.
Os tempos sao associados por ``tempo_transiente_s`` e interpolados; o indice
da troca nunca e usado como identidade.  Escreve CSV, JSON e dois PNG no
diretorio de saida, sem alterar os casos de origem.

Uso:
  analisa_parcial_cad_e4.py SNAPPY GMSH SAIDA --fim-seguro 8640
"""
from __future__ import print_function

import argparse
import csv
import glob
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


def le_troca(caso, indice):
    caminho = os.path.join(caso, "termica_trocas", "troca_%04d.json" % indice)
    with open(caminho) as arquivo:
        dado = json.load(arquivo)
    zonas = {}
    for casa in dado["casas"]:
        for zona in casa["zonas"]:
            zonas[(casa["nome"], zona["nome"])] = zona["temperatura_ar_interno_K"]
    return dado["tempo_transiente_s"], zonas


class Serie(object):
    def __init__(self, caso):
        self.caso = caso
        nomes = glob.glob(os.path.join(caso, "termica_trocas", "troca_*.json"))
        self.indices = sorted(int(os.path.basename(nome)[6:-5]) for nome in nomes)
        if not self.indices:
            raise ValueError("sem trocas em " + caso)
        self.cache = {}

    def troca(self, posicao):
        indice = self.indices[posicao]
        if indice not in self.cache:
            self.cache[indice] = le_troca(self.caso, indice)
        return self.cache[indice]

    def em(self, tempo):
        """Interpola zonas no instante fisico, sem usar indice como identidade."""
        baixo = 0
        alto = len(self.indices) - 1
        t_baixo, z_baixo = self.troca(baixo)
        t_alto, z_alto = self.troca(alto)
        if tempo < t_baixo or tempo > t_alto:
            raise ValueError("tempo %.12g fora de %.12g..%.12g em %s" %
                             (tempo, t_baixo, t_alto, self.caso))
        while alto - baixo > 1:
            meio = (baixo + alto) // 2
            if self.troca(meio)[0] <= tempo:
                baixo = meio
            else:
                alto = meio
        t0, z0 = self.troca(baixo)
        t1, z1 = self.troca(alto)
        if set(z0) != set(z1):
            raise ValueError("zonas mudaram entre trocas em " + self.caso)
        if t1 <= t0:
            raise ValueError("tempo de troca nao crescente em " + self.caso)
        peso = (tempo - t0) / (t1 - t0)
        return dict((chave, z0[chave] + peso * (z1[chave] - z0[chave]))
                    for chave in z0)


def escreve_csv(caminho, cabecalho, linhas):
    with open(caminho, "w") as arquivo:
        writer = csv.writer(arquivo)
        writer.writerow(cabecalho)
        writer.writerows(linhas)


def grafico_temperaturas(saida, amostras, casas):
    figura, eixos = plt.subplots(2, 2, figsize=(14, 9), sharex=True)
    for casa, eixo in zip(casas, eixos.flat):
        zonas = sorted(set(a["zona"] for a in amostras if a["casa"] == casa))
        for zona in zonas:
            pontos = [a for a in amostras if a["casa"] == casa and a["zona"] == zona]
            horas = [a["tempo_s"] / 3600.0 for a in pontos]
            cor = eixo.plot(horas, [a["T_snappy_K"] for a in pontos], label=zona)[0].get_color()
            eixo.plot(horas, [a["T_gmsh_K"] for a in pontos], "--", color=cor)
        eixo.set_title("Casa " + casa)
        eixo.set_ylabel("T interna (K)")
        eixo.grid(True)
        eixo.legend(fontsize=7, ncol=2)
    for eixo in eixos[1, :]:
        eixo.set_xlabel("tempo fisico (h)")
    figura.suptitle("20 zonas: linha cheia snappy, tracejada Gmsh")
    figura.tight_layout(rect=[0, 0, 1, 0.96])
    figura.savefig(os.path.join(saida, "temperaturas_por_zona.png"), dpi=160)
    plt.close(figura)


def grafico_diferencas(saida, amostras, casas):
    figura, eixos = plt.subplots(2, 2, figsize=(14, 9), sharex=True)
    for casa, eixo in zip(casas, eixos.flat):
        zonas = sorted(set(a["zona"] for a in amostras if a["casa"] == casa))
        for zona in zonas:
            pontos = [a for a in amostras if a["casa"] == casa and a["zona"] == zona]
            eixo.plot([a["tempo_s"] / 3600.0 for a in pontos],
                      [a["delta_K"] for a in pontos], label=zona)
        eixo.set_title("Casa " + casa)
        eixo.set_ylabel("T snappy - T Gmsh (K)")
        eixo.grid(True)
        eixo.legend(fontsize=7, ncol=2)
    for eixo in eixos[1, :]:
        eixo.set_xlabel("tempo fisico (h)")
    figura.suptitle("Diferenca por zona em instantes fisicos iguais")
    figura.tight_layout(rect=[0, 0, 1, 0.96])
    figura.savefig(os.path.join(saida, "diferencas_por_zona.png"), dpi=160)
    plt.close(figura)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snappy")
    parser.add_argument("gmsh")
    parser.add_argument("saida")
    parser.add_argument("--fim-seguro", type=float, required=True)
    parser.add_argument("--intervalo", type=float, default=288.0)
    args = parser.parse_args()
    if args.fim_seguro <= 0 or args.intervalo <= 0:
        raise ValueError("fim e intervalo devem ser positivos")
    os.makedirs(args.saida, exist_ok=True)
    snappy = Serie(args.snappy)
    gmsh = Serie(args.gmsh)
    amostras = []
    n = int(args.fim_seguro // args.intervalo)
    for indice in range(1, n + 1):
        tempo = indice * args.intervalo
        a = snappy.em(tempo)
        b = gmsh.em(tempo)
        if set(a) != set(b):
            raise ValueError("IDs de zona diferentes em %.12g s" % tempo)
        for casa, zona in sorted(a):
            amostras.append({"tempo_s": tempo, "casa": casa, "zona": zona,
                             "T_snappy_K": a[(casa, zona)],
                             "T_gmsh_K": b[(casa, zona)],
                             "delta_K": a[(casa, zona)] - b[(casa, zona)]})
    resumo = []
    for casa, zona in sorted(set((a["casa"], a["zona"]) for a in amostras)):
        pontos = [a for a in amostras if a["casa"] == casa and a["zona"] == zona]
        pior = max(pontos, key=lambda item: abs(item["delta_K"]))
        resumo.append({"casa": casa, "zona": zona,
                       "media_abs_delta_K": sum(abs(a["delta_K"]) for a in pontos) / len(pontos),
                       "max_abs_delta_K": abs(pior["delta_K"]),
                       "tempo_max_s": pior["tempo_s"],
                       "delta_no_max_K": pior["delta_K"]})
    pior_global = max(amostras, key=lambda item: abs(item["delta_K"]))
    escreve_csv(os.path.join(args.saida, "zonas_por_instante.csv"),
                ["tempo_s", "casa", "zona", "T_snappy_K", "T_gmsh_K", "delta_K"],
                [[a["tempo_s"], a["casa"], a["zona"], a["T_snappy_K"],
                  a["T_gmsh_K"], a["delta_K"]] for a in amostras])
    escreve_csv(os.path.join(args.saida, "resumo_por_zona.csv"),
                ["casa", "zona", "media_abs_delta_K", "max_abs_delta_K", "tempo_max_s", "delta_no_max_K"],
                [[a["casa"], a["zona"], a["media_abs_delta_K"], a["max_abs_delta_K"],
                  a["tempo_max_s"], a["delta_no_max_K"]] for a in resumo])
    metadados = {"fim_seguro_s": args.fim_seguro, "intervalo_s": args.intervalo,
                 "instantes": n, "zonas": len(resumo),
                 "max_abs_delta_K": abs(pior_global["delta_K"]),
                 "pior": pior_global,
                 "media_abs_delta_K": sum(abs(a["delta_K"]) for a in amostras) / len(amostras),
                 "metodo": "interpolacao por tempo_transiente_s; indice_troca nao e identidade"}
    with open(os.path.join(args.saida, "resumo_global.json"), "w") as arquivo:
        json.dump(metadados, arquivo, indent=2, sort_keys=True)
        arquivo.write("\n")
    casas = sorted(set(a["casa"] for a in amostras))
    grafico_temperaturas(args.saida, amostras, casas)
    grafico_diferencas(args.saida, amostras, casas)
    print(json.dumps(metadados, sort_keys=True))


if __name__ == "__main__":
    main()

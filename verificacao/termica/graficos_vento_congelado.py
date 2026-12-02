#!/usr/bin/env python3
"""Desenha comparacoes a partir do JSON produzido pela comparacao D95."""
import argparse
import json
import math
import os
import re
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

RAIZ = os.path.normpath(os.path.join(os.path.dirname(__file__), "../.."))
sys.path.insert(0, os.path.join(RAIZ, "geometria"))
import gera_vistas_termicas_paralelas as vistas

CORES = ("#0072b2", "#d55e00", "#009e73", "#cc79a7")
PADRAO = re.compile(r"^([^/]+)/(terreo|superior)_q([0-3])$")


def organiza(dados):
    intervalo = dados["intervalo_s"]
    fim = dados["fim_s"]
    if not all(math.isfinite(x) and x > 0 for x in (intervalo, fim)):
        raise ValueError("fim ou intervalo invalido")
    quantidade = round(fim / intervalo)
    if not math.isclose(quantidade * intervalo, fim, abs_tol=1e-8):
        raise ValueError("fim nao coincide com gravacoes")
    series = {}
    for amostra in dados["amostras_zonas"]:
        nome = amostra["zona"]
        match = PADRAO.fullmatch(nome)
        if not match:
            raise ValueError("zona invalida: " + nome)
        valores = (amostra["tempo_s"], amostra["referencia_K"],
                   amostra["congelado_K"], amostra["diferenca_K"])
        if not all(math.isfinite(x) for x in valores):
            raise ValueError("amostra nao finita: " + nome)
        if not math.isclose(valores[2] - valores[1], valores[3], abs_tol=1e-8):
            raise ValueError("diferenca inconsistente: " + nome)
        series.setdefault(nome, []).append(valores)
    if len(series) != 20:
        raise ValueError("esperadas 20 zonas")
    grupos = {}
    for nome, valores in sorted(series.items()):
        casa, pavimento, quadrante = PADRAO.fullmatch(nome).groups()
        if len(valores) != quantidade or any(
                not math.isclose(v[0], intervalo * i, abs_tol=1e-7)
                for i, v in enumerate(valores, 1)):
            raise ValueError("tempos ausentes ou fora de ordem: " + nome)
        grupos.setdefault((casa, pavimento), {})[int(quadrante)] = valores
    if len(grupos) != 5 or any(set(q) != set(range(4)) for q in grupos.values()):
        raise ValueError("esperados cinco pavimentos com quatro quadrantes")
    externo = dados["temperatura_externa"]
    if len(externo) != quantidade:
        raise ValueError("serie externa incompleta")
    for i, item in enumerate(externo, 1):
        if (not all(math.isfinite(item[k]) for k in ("tempo_s", "max_abs", "rms"))
                or not math.isclose(item["tempo_s"], intervalo * i, abs_tol=1e-7)
                or not 0 <= item["rms"] <= item["max_abs"]):
            raise ValueError("serie externa invalida")
    return grupos, externo


def grafico_zonas(grupos, casas, destino, diferencas):
    fig, eixos = plt.subplots(5, 1, figsize=(14, 17), sharex=True)
    for eixo, ((casa, pavimento), quadrantes) in zip(eixos, sorted(grupos.items())):
        if casa not in casas:
            raise ValueError("casa ausente na geometria: " + casa)
        for q, cor in enumerate(CORES):
            dados = quadrantes[q]
            tempos = [v[0] / 3600.0 for v in dados]
            if diferencas:
                eixo.plot(tempos, [v[3] for v in dados], color=cor)
            else:
                eixo.plot(tempos, [v[1] - 273.15 for v in dados], color=cor)
                eixo.plot(tempos, [v[2] - 273.15 for v in dados],
                          color=cor, linestyle="--")
        if diferencas:
            eixo.axhline(0, color="0.35", linewidth=0.8)
        eixo.set_ylabel("Casa {} ({})\n{}\n{}".format(
            casa, casas[casa], pavimento, "ΔT (°C)" if diferencas else "T (°C)"))
        eixo.grid(True, alpha=0.3)
    eixos[-1].set_xlabel("Tempo de simulação (h)")
    eixos[-1].set_xlim(0, tempos[-1])
    itens = [Line2D([0], [0], color=cor, label=nome)
             for cor, nome in zip(CORES, vistas.QUADRANTES)]
    if not diferencas:
        itens.extend((Line2D([0], [0], color="black", label="Referencia"),
                      Line2D([0], [0], color="black", linestyle="--",
                             label="Vento congelado")))
    fig.legend(handles=itens, loc="upper center", ncol=len(itens),
               bbox_to_anchor=(0.5, 0.96))
    fig.suptitle(
        "Diferença: vento congelado − referência" if diferencas
        else "Temperatura dos 20 aposentos: referência e vento congelado",
        fontsize=15)
    fig.text(0.5, 0.02,
             "Diagnóstico experimental; não isola o efeito do vento "
             "nem valida a física. Escalas verticais independentes.",
             ha="center", fontsize=9)
    fig.tight_layout(rect=(0, 0.04, 1, 0.92))
    fig.savefig(destino, dpi=140)
    plt.close(fig)


def grafico_externo(externo, destino):
    tempos = [item["tempo_s"] / 3600.0 for item in externo]
    fig, eixo = plt.subplots(figsize=(12, 5))
    eixo.plot(tempos, [item["max_abs"] for item in externo],
              label="Máximo absoluto por célula")
    eixo.plot(tempos, [item["rms"] for item in externo],
              label="RMS por célula (não ponderado por volume)")
    eixo.set(xlim=(0, tempos[-1]), xlabel="Tempo de simulação (h)",
             ylabel="Diferença de temperatura (°C)",
             title="Temperatura externa: vento congelado − referência")
    eixo.grid(True, alpha=0.3)
    eixo.legend()
    fig.text(0.5, 0.01,
             "Diagnóstico experimental; células da malha completa, não apenas janelas.",
             ha="center", fontsize=9)
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    fig.savefig(destino, dpi=140)
    plt.close(fig)


def executa(comparacao, destino):
    if os.path.exists(destino):
        raise ValueError("destino ja existe: " + destino)
    with open(comparacao) as arquivo:
        dados = json.load(arquivo)
    grupos, externo = organiza(dados)
    superficies = vistas.le_superficies(
        dados["congelado"], "{:g}".format(dados["intervalo_s"]))
    casas = vistas.identifica_casas(superficies)
    os.makedirs(destino)
    grafico_zonas(grupos, casas, os.path.join(destino, "temperaturas_comparadas.png"), False)
    grafico_zonas(grupos, casas, os.path.join(destino, "diferencas_aposentos.png"), True)
    grafico_externo(externo, os.path.join(destino, "diferencas_ar_externo.png"))
    print("Graficos comparativos em " + destino)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("comparacao")
    parser.add_argument("destino")
    args = parser.parse_args()
    executa(os.path.abspath(args.comparacao), os.path.abspath(args.destino))


if __name__ == "__main__":
    main()

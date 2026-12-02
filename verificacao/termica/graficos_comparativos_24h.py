#!/usr/bin/env python3
"""Graficos comparativos dos casos termicos que rodaram 24 h.

Casos: D93 (Python, vento acoplado), E01 (C++, vento acoplado), D95 (Python,
vento congelado da D93, troca a cada 100 passos), E02 (C++, vento congelado da
E01, idem) e E03 (C++, vento congelado da D93, idem; mesmo vento da D95).
As zonas sao amostradas por tempo (Serie, de compara_zonas_por_tempo.py), pois
o passo adaptativo faz o indice da troca divergir entre as rodadas.

Pares comparados (cada um isola uma coisa):
  E01 - D93: acoplamento C++ contra Python, vento acoplado;
  D95 - D93: efeito de congelar o vento (Python);
  E02 - E01: efeito de congelar o vento (C++);
  E03 - D95: C++ contra Python com o MESMO vento congelado e o mesmo
             intervaloPassos; e a validacao do intervaloPassos > 1.
Nao se compara E02 com D95: os ventos congelados vem de rodadas diferentes e o
U em t = 36000 s difere entre elas (a comparacao mede o vento, nao o acoplamento).

Gera em DESTINO: temperaturas_por_casa, diferenca_no_tempo, erro_por_zona e
tempo_de_execucao, cada um em PDF e PNG.

Uso: graficos_comparativos_24h.py DESTINO [--intervalo 288] [--fim 86400]
"""
import argparse
import glob
import json
import os
import re
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.normpath(os.path.join(AQUI, "../.."))
sys.path.insert(0, AQUI)
from compara_zonas_por_tempo import Serie  # noqa: E402

WORK = os.path.join(RAIZ, "workspace")

# (rotulo, pasta, estilo de linha, cor, acoplamento, vento)
CASOS = [
    ("D93 Python, vento acoplado", "D93_quadrantes_24h_preparado", "-", "#1f77b4"),
    ("E01 C++, vento acoplado", "E01_cpp_quadrantes_18h", "--", "#d62728"),
    ("D95 Python, vento congelado", "D95_vento_cem_24h", ":", "#2ca02c"),
    ("E02 C++, vento congelado (da E01)", "E02_cpp_vento_cem_24h", "-.", "#9467bd"),
    ("E03 C++, vento congelado (da D93)", "E03_cpp_vento_cem_d93_24h",
     (0, (3, 1, 1, 1)), "#ff7f0e"),
]

# ClockTime total (s), do log da ultima execucao de cada caso; a E01 soma a
# rodada de 18 h e a retomada de 18 a 24 h. A E02 e lida dos logs do caso.
CLOCK_CONHECIDO = {
    "D93_quadrantes_24h_preparado": 162724.0,
    "E01_cpp_quadrantes_18h": 13355.0,
    "D95_vento_cem_24h": 4212.0,
}


def clock_dos_logs(pasta):
    total = 0.0
    for log in sorted(glob.glob(os.path.join(pasta, "log.slurm_termico.*.out"))):
        ultimo = None
        with open(log, errors="replace") as arquivo:
            for linha in arquivo:
                m = re.search(r"ClockTime = (\d+) s", linha)
                if m:
                    ultimo = float(m.group(1))
        if ultimo is not None:
            total += ultimo
    return total


def salva(fig, destino, nome):
    for ext in ("pdf", "png"):
        fig.savefig(os.path.join(destino, "%s.%s" % (nome, ext)), dpi=130,
                    bbox_inches="tight")
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destino")
    parser.add_argument("--intervalo", type=float, default=288.0)
    parser.add_argument("--fim", type=float, default=86400.0)
    args = parser.parse_args()
    os.makedirs(args.destino, exist_ok=True)

    series = []
    for rotulo, pasta, estilo, cor in CASOS:
        caminho = os.path.join(WORK, pasta)
        concluido = os.path.join(caminho, "termica_concluida.json")
        if not os.path.isfile(concluido):
            print("AVISO: %s sem termica_concluida.json; caso ignorado" % pasta)
            continue
        with open(concluido) as arquivo:
            if abs(json.load(arquivo).get("tempo_s", 0.0) - args.fim) > 1e-6:
                print("AVISO: %s nao chegou a t = %g s; caso ignorado" % (pasta, args.fim))
                continue
        series.append((rotulo, pasta, estilo, cor, Serie(caminho)))
    if len(series) < 2:
        print("FALHA: menos de dois casos disponiveis")
        return 1

    tempos = []
    k = 1
    while k * args.intervalo <= args.fim + 1e-9:
        tempos.append(k * args.intervalo)
        k += 1
    horas = [t / 3600.0 for t in tempos]
    dados = []
    for rotulo, pasta, estilo, cor, serie in series:
        print("amostrando %s" % rotulo)
        dados.append([serie.em(t) for t in tempos])
    chaves = sorted(dados[0][0])

    casas = sorted(set(c for c, _ in chaves))
    fig, eixos = plt.subplots(len(casas), 1, figsize=(11, 3.2 * len(casas)),
                              sharex=True)
    cores_zona = plt.cm.tab10.colors
    for eixo, casa in zip(eixos, casas):
        zonas = [z for c, z in chaves if c == casa]
        for i, zona in enumerate(zonas):
            for (rotulo, pasta, estilo, cor, serie), amostra in zip(series, dados):
                eixo.plot(horas, [a[(casa, zona)] - 273.15 for a in amostra],
                          linestyle=estilo, color=cores_zona[i % 10], lw=1.2)
        eixo.set_ylabel("T ar interno (°C)")
        eixo.set_title("Casa %s (%s)" % (casa, ", ".join(zonas)), fontsize=9)
        eixo.grid(alpha=0.3)
    eixos[-1].set_xlabel("tempo (h)")
    legenda = [plt.Line2D([], [], color="k", ls=s[2], label=s[0]) for s in series]
    eixos[0].legend(handles=legenda, fontsize=8, loc="best", ncol=2)
    fig.suptitle("Temperatura do ar interno das zonas: cor = zona, traço = caso",
                 y=1.0)
    fig.tight_layout()
    salva(fig, args.destino, "temperaturas_por_casa")

    # Diferencas: cada caso contra a D93 e, nos congelados, C++ contra Python.
    # Pares com a mesma origem de vento ou com a mesma referencia: o que cada um
    # isola esta no docstring.
    pares = []
    nomes = [s[1] for s in series]
    indice = dict((n, i) for i, n in enumerate(nomes))
    for a, b in (("E01_cpp_quadrantes_18h", "D93_quadrantes_24h_preparado"),
                 ("D95_vento_cem_24h", "D93_quadrantes_24h_preparado"),
                 ("E02_cpp_vento_cem_24h", "E01_cpp_quadrantes_18h"),
                 ("E03_cpp_vento_cem_d93_24h", "D95_vento_cem_24h")):
        if a in indice and b in indice:
            pares.append((a, b))
    rot = dict((s[1], s[0].split(",")[0]) for s in series)
    cor_de = dict((s[1], s[3]) for s in series)
    estilo_de = dict((s[1], s[2]) for s in series)

    maximos = {}
    fig, eixo = plt.subplots(figsize=(11, 5))
    for a, b in pares:
        ia, ib = indice[a], indice[b]
        valores = []
        por_zona = dict((c, 0.0) for c in chaves)
        for za, zb in zip(dados[ia], dados[ib]):
            diffs = [abs(za[c] - zb[c]) for c in chaves]
            valores.append(max(diffs))
            for c, d in zip(chaves, diffs):
                por_zona[c] = max(por_zona[c], d)
        maximos[(a, b)] = por_zona
        eixo.semilogy(horas, [max(v, 1e-12) for v in valores],
                      linestyle=estilo_de[a],
                      color=cor_de[a], lw=1.3,
                      label="%s − %s (máx %.2g K)" % (rot[a], rot[b], max(valores)))
    eixo.set_xlabel("tempo (h)")
    eixo.set_ylabel("máx |ΔT| entre as 20 zonas (K)")
    eixo.set_title("Diferença de temperatura de zona entre casos")
    eixo.grid(alpha=0.3, which="both")
    eixo.legend(fontsize=8)
    fig.tight_layout()
    salva(fig, args.destino, "diferenca_no_tempo")

    fig, eixo = plt.subplots(figsize=(13, 5))
    largura = 0.8 / max(1, len(pares))
    for j, (a, b) in enumerate(pares):
        eixo.bar([i + j * largura for i in range(len(chaves))],
                 [max(maximos[(a, b)][c], 1e-12) for c in chaves], largura,
                 color=cor_de[a], alpha=0.5 + 0.1 * (j % 3),
                 label="%s − %s" % (rot[a], rot[b]))
    eixo.set_yscale("log")
    eixo.set_xticks([i + 0.4 - largura / 2 for i in range(len(chaves))])
    eixo.set_xticklabels(["%s/%s" % c for c in chaves], rotation=70, fontsize=7,
                         ha="right")
    eixo.set_ylabel("máx |ΔT| ao longo de 24 h (K)")
    eixo.set_title("Diferença máxima por zona")
    eixo.grid(alpha=0.3, axis="y", which="both")
    eixo.legend(fontsize=7)
    fig.tight_layout()
    salva(fig, args.destino, "erro_por_zona")

    relogio = []
    for rotulo, pasta, estilo, cor, serie in series:
        valor = CLOCK_CONHECIDO.get(pasta) or clock_dos_logs(os.path.join(WORK, pasta))
        relogio.append((rotulo, valor, cor))
    fig, eixo = plt.subplots(figsize=(9, 4))
    ordem = list(reversed(relogio))
    eixo.barh([r[0] for r in ordem], [r[1] / 3600.0 for r in ordem],
              color=[r[2] for r in ordem])
    referencia = dict((r[0], r[1]) for r in relogio).get(CASOS[0][0])
    for i, (rotulo, valor, cor) in enumerate(ordem):
        texto = "%.2f h" % (valor / 3600.0)
        if referencia and valor > 0:
            texto += "  (%.1f× vs D93)" % (referencia / valor)
        eixo.text(valor / 3600.0, i, " " + texto, va="center", fontsize=8)
    eixo.set_xscale("log")
    eixo.set_xlabel("tempo de parede (h, escala log)")
    eixo.set_title("Tempo de execução de 24 h simuladas (8 tarefas)")
    eixo.set_xlim(left=0.05, right=max(r[1] for r in relogio) / 3600.0 * 8)
    eixo.grid(alpha=0.3, axis="x", which="both")
    fig.tight_layout()
    salva(fig, args.destino, "tempo_de_execucao")

    for (a, b), por_zona in maximos.items():
        print("%s - %s: max %.3e K, media %.3e K" % (
            rot[a], rot[b], max(por_zona.values()),
            sum(por_zona.values()) / len(por_zona)))
    for r in relogio:
        print("%s: %.0f s" % (r[0], r[1]))
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Converte uma gravacao de rodada real na referencia que o teste_glue le.

A gravacao nasce de uma rodada com MQC_GRAVA_ENTRADAS=<pasta> (ver
termica/external_coupled_quadrantes.py: grava_entrada):
  <pasta>/geometria/{patchFaces,patchPoints}
  <pasta>/NNNN/{T.out,qr.out,qprimaryRad_0.out}   o que o CFD escreveu
  <pasta>/NNNN/{T.in,troca.json}                  o que o Python respondeu
As respostas do Python vem da propria rodada (nao sao recalculadas), entao o
teste C++ compara contra o que o acoplamento real entregou ao CFD.

O contrato (caso_quadrantes.json) e o da rodada. As trocas tem de comecar em
0001 e ser contiguas: o C++ parte do seu proprio `inicializa`, como o Python.
As mutacoes de entrada sao reexecutadas aqui sobre os dados da 1a troca.

Uso: converte_gravacao_glue_cpp.py <gravacao> <caso_quadrantes.json> <saida.txt>
     [--max-trocas N]
"""
import argparse
import json
import os
import sys

os.environ.pop("MQC_GRAVA_ENTRADAS", None)   # a reexecucao das mutacoes nao grava
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gera_referencia_glue_cpp as ger

glue = ger.glue
ext = glue.ext


def le_troca(pasta, blocos):
    """(dados por patch, delta, resultado, T aplicadas) de uma troca gravada."""
    por_t = ext.separa_por_patch(
        blocos, ext.le_linhas_numericas(os.path.join(pasta, "T.out"), 4))
    por_qr = ext.separa_por_patch(
        blocos, ext.le_linhas_numericas(os.path.join(pasta, "qr.out"), 2))
    por_p = ext.separa_por_patch(
        blocos, ext.le_linhas_numericas(
            os.path.join(pasta, "qprimaryRad_0.out"), 2))
    dados = {}
    for patch, n in blocos:
        dados[patch] = [(por_t[patch][i][0], por_t[patch][i][1],
                         por_t[patch][i][2], por_qr[patch][i][0],
                         por_p[patch][i][0]) for i in range(n)]
    with open(os.path.join(pasta, "troca.json")) as arq:
        resultado = json.load(arq)
    aplicadas = [float(l.split()[0]) for l in
                 open(os.path.join(pasta, "T.in")).read().splitlines()
                 if not l.startswith("#")]
    return dados, resultado["delta_t_s"], resultado, aplicadas


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("gravacao")
    ap.add_argument("contrato")
    ap.add_argument("saida")
    ap.add_argument("--max-trocas", type=int, default=0)
    a = ap.parse_args()

    trocas = sorted(d for d in os.listdir(a.gravacao)
                    if d.isdigit() and len(d) == 4)
    if a.max_trocas:
        trocas = trocas[:a.max_trocas]
    if not trocas or [int(d) for d in trocas] != list(range(1, len(trocas) + 1)):
        raise SystemExit("trocas ausentes ou nao contiguas a partir de 0001")

    with open(a.contrato) as arq:
        contrato = json.load(arq)
    geom = os.path.join(a.gravacao, "geometria")
    blocos = ext.le_blocos_geometria(os.path.join(geom, "patchFaces"))
    pesos, areas = glue.prepara_pesos(geom, blocos)

    out = ger.emite_cabecalho(contrato, blocos, pesos, areas, len(trocas))
    dados0 = delta0 = None
    for d in trocas:
        dados, delta, resultado, aplicadas = le_troca(
            os.path.join(a.gravacao, d), blocos)
        if dados0 is None:
            dados0, delta0 = dados, delta
        out.extend(ger.emite_passo(blocos, delta, dados, resultado,
                                   aplicadas, "%.17g"))
    out.extend(ger.emite_mutacoes(blocos, pesos, areas, contrato, dados0, delta0,
                                  verbose=False))
    out.append("fim")
    with open(a.saida, "w") as arq:
        arq.write("\n".join(out) + "\n")
    print("%d faces, %d trocas, %d linhas em %s" % (
        sum(n for _, n in blocos), len(trocas), len(out), a.saida))


if __name__ == "__main__":
    main()

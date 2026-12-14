#!/usr/bin/env python3
"""Escreve o contrato termico em texto que o functionObject zonasTermicas le.

Parte do caso_quadrantes.json do caso (o mesmo que o Python le) e acrescenta o
centro dos quadrantes de cada casa (xm, ym), que o Python obtem em
gera_geometria.casa_geometria. Formato em
microclimaQuarteiraoCpp/nucleo/include/mqc/contrato_texto.hpp.

Uso: gera_contrato_cpp.py <caso> [<saida>]   (padrao: <caso>/constant/zonasTermicas.contrato)
"""
import json
import os
import sys

RAIZ = os.path.normpath(os.path.join(os.path.dirname(__file__), "../.."))
sys.path.insert(0, os.path.join(RAIZ, "geometria"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gera_geometria
import gera_referencia_zonas_cpp as zonas


def linhas_contrato(contrato):
    parametros = gera_geometria.le_parametros()
    casas = gera_geometria.le_casas()
    dimensoes = gera_geometria.dimensoes(parametros)
    out = ["# gerado por verificacao/termica/gera_contrato_cpp.py",
           "ceu %s" % zonas.f(contrato["temperatura_ceu_K"])]
    for casa in contrato["casas"]:
        nome = casa["nome"]
        if nome not in casas:
            # casa fora do E4: sem centro de quadrantes, so aceita pesos
            # declarados (o functionObject recusa patch sem peso nem corte)
            continue
        geo = gera_geometria.casa_geometria(
            nome, casas[nome], parametros, dimensoes)
        out.append("corte %s %s %s" % (
            nome, zonas.f(geo["xm"]), zonas.f((geo["ya"] + geo["yb"]) / 2.0)))
    for casa in contrato["casas"]:
        out.extend(zonas.linhas_casa(casa, com_cfd=True))
    for patch, pesos in sorted(contrato.get("pesos_declarados", {}).items()):
        out.append("pesos %s %s" % (patch, " ".join(zonas.f(w) for w in pesos)))
    return out


def main():
    caso = os.path.abspath(sys.argv[1])
    saida = (sys.argv[2] if len(sys.argv) > 2 else
             os.path.join(caso, "constant", "zonasTermicas.contrato"))
    with open(os.path.join(caso, "caso_quadrantes.json")) as arq:
        contrato = json.load(arq)
    linhas = linhas_contrato(contrato)
    with open(saida, "w") as arq:
        arq.write("\n".join(linhas) + "\n")
    print("%d linhas em %s" % (len(linhas), saida))


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Gera o dicionario setExprFields do perfil de equilibrio para uma rodada."""
import json
import math
import os
import sys

RAIZ = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))


def numero(valor):
    return "{:.12g}".format(valor)


def carrega():
    with open(os.path.join(RAIZ, "fisica", "parametros_fisicos.json")) as f:
        dados = json.load(f)
    parametros = {chave: item["valor"] for chave, item in dados["parametros"].items()}
    with open(os.path.join(RAIZ, "fisica", "perfil_referencia.json")) as f:
        perfil = json.load(f)
    if perfil.get("entrada") != parametros:
        sys.exit("ERRO: perfil_referencia.json defasado; rode python3 fisica/perfil_vento.py")
    return parametros, perfil


def dicionario(parametros, perfil):
    kappa = parametros["kappa"]
    cmu = parametros["Cmu"]
    z0 = parametros["z0_m"]
    d = parametros["d_m"]
    uref = parametros["Uref_m_s"]
    zref = parametros["Zref_m"]
    if kappa <= 0 or cmu <= 0 or z0 <= 0 or zref - d + z0 <= z0:
        raise ValueError("parametros invalidos para o perfil de equilibrio")

    ustar = kappa * uref / math.log((zref - d + z0) / z0)
    flow = "vector({}, {}, {})".format(*(numero(v) for v in perfil["flowDir"]))
    altura = "(pos().z() - {} + {})".format(numero(d), numero(z0))
    velocidade = (
        "{} * ({} / {}) * log({} / {})"
        .format(flow, numero(ustar), numero(kappa), altura, numero(z0))
    )
    energia = "{} + 0 * pos().z()".format(
        numero(ustar * ustar / math.sqrt(cmu))
    )
    dissipacao = "{} / ({} * {})".format(
        numero(ustar * ustar * ustar), numero(kappa), altura
    )

    return """FoamFile
{{
    version     2.0;
    format      ascii;
    class       dictionary;
    object      setExprFieldsDict;
}}

expressions
(
    U
    {{
        field       U;
        dimensions  [0 1 -1 0 0 0 0];
        keepPatches true;
        expression
        #{{ {velocidade} #}};
    }}
    k
    {{
        field       k;
        dimensions  [0 2 -2 0 0 0 0];
        keepPatches true;
        expression
        #{{ {energia} #}};
    }}
    epsilon
    {{
        field       epsilon;
        dimensions  [0 2 -3 0 0 0 0];
        keepPatches true;
        expression
        #{{ {dissipacao} #}};
    }}
);
""".format(velocidade=velocidade, energia=energia, dissipacao=dissipacao)


def main():
    if len(sys.argv) != 2:
        sys.exit("uso: python3 fisica/gera_campo_inicial.py <diretorio-da-rodada>")
    caso = os.path.abspath(sys.argv[1])
    for campo in ("U", "k", "epsilon"):
        caminho = os.path.join(caso, "0", campo)
        if not os.path.isfile(caminho):
            sys.exit("ERRO: campo ausente: {}".format(caminho))

    parametros, perfil = carrega()
    texto = dicionario(parametros, perfil)
    pasta = os.path.join(caso, "system")
    if not os.path.isdir(pasta):
        sys.exit("ERRO: diretorio system ausente: {}".format(pasta))
    destino = os.path.join(pasta, "setExprFieldsDict")
    with open(destino, "w") as f:
        f.write(texto)
    print("dicionario do campo inicial: {}".format(destino))


if __name__ == "__main__":
    main()

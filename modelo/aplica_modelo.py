#!/usr/bin/env python3
"""Aplica o modelo do vento (Fase 4, D57) aos cenarios da familia quarteirao.

Python 3.6, so stdlib.

Fonte unica:
    modelo/system/{controlDict,fvSchemes,fvSolution}     copiados como estao
    fisica/parametros_fisicos.json                        gera constant/transportProperties
                                                          e constant/turbulenceProperties

Escreve em familias/quarteirao/cenarios/<E>/{system,constant}/. Substitui os
dicionarios minimos que geometria/gera_geometria.py grava para o checkMesh, entao
**rode depois de gera_geometria.py** (que os reescreve). Nao escreve 0/ (Fases 5 e 6).

sigmaEps nao e digitado: sai da condicao de consistencia do k-epsilon com o perfil
logaritmico de equilibrio,
    sigmaEps = kappa^2 / ((C2 - C1) * sqrt(Cmu))            (HW:p. 358, citado no tutorial)
Com kappa 0,40, Cmu 0,09, C1 1,44 e C2 1,92 da 1,111, e o tutorial usa 1,11. A
igualdade e a unica conferencia contra o tutorial; a equacao em si nao foi conferida
contra o artigo. C1 e C2 sao os valores padrao do kEpsilon, lidos no tutorial.

Uso:
    python3 modelo/aplica_modelo.py [E0a E0b E1 E2 E3 E4]    # padrao: os seis
    python3 modelo/aplica_modelo.py --conferir               # nao escreve; sai 1 se defasou
"""
import json
import math
import os
import sys

RAIZ = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
CENARIOS = ("E0a", "E0b", "E1", "E2", "E3", "E4")
C1, C2 = 1.44, 1.92
ESTATICOS = ("controlDict", "fvSchemes", "fvSolution")

CABECALHO = """FoamFile
{{
    version     2.0;
    format      ascii;
    class       dictionary;
    object      {};
}}

// Gerado por modelo/aplica_modelo.py (D57) a partir de fisica/parametros_fisicos.json.
// Nao editar aqui: edite a fonte e rode de novo.

"""


def parametros():
    with open(os.path.join(RAIZ, "fisica", "parametros_fisicos.json")) as f:
        return {k: v["valor"] for k, v in json.load(f)["parametros"].items()}


def sigma_eps(p):
    return p["kappa"] ** 2 / ((C2 - C1) * math.sqrt(p["Cmu"]))


def texto_transport(p):
    return CABECALHO.format("transportProperties") + \
        "transportModel Newtonian;\n\nnu              {:g};\n".format(p["nu_m2_s"])


def texto_turbulence(p):
    return CABECALHO.format("turbulenceProperties") + (
        "simulationType  RAS;\n\n"
        "RAS\n{{\n"
        "    RASModel        kEpsilon;\n"
        "    turbulence      on;\n"
        "    printCoeffs     on;\n\n"
        "    kEpsilonCoeffs\n    {{\n"
        "        Cmu         {Cmu:g};\n"
        "        C1          {c1:g};\n"
        "        C2          {c2:g};\n"
        "        sigmaEps    {se:.4f};   // kappa^2/((C2-C1)*sqrt(Cmu))\n"
        "    }}\n}}\n").format(Cmu=p["Cmu"], c1=C1, c2=C2, se=sigma_eps(p))


def alvos(p):
    """{caminho relativo ao cenario: texto esperado}"""
    r = {"constant/transportProperties": texto_transport(p),
         "constant/turbulenceProperties": texto_turbulence(p)}
    for nome in ESTATICOS:
        with open(os.path.join(RAIZ, "modelo", "system", nome)) as f:
            r["system/" + nome] = f.read()
    return r


def main():
    args = sys.argv[1:]
    conferir = "--conferir" in args
    cens = [a for a in args if not a.startswith("--")] or list(CENARIOS)
    esperado = alvos(parametros())
    defasados = []
    for c in cens:
        pasta = os.path.join(RAIZ, "familias", "quarteirao", "cenarios", c)
        if not os.path.isdir(pasta):
            sys.exit("cenario inexistente: {}".format(pasta))
        for rel, texto in sorted(esperado.items()):
            caminho = os.path.join(pasta, rel)
            atual = open(caminho).read() if os.path.exists(caminho) else None
            if atual == texto:
                continue
            if conferir:
                defasados.append("{}/{}".format(c, rel))
            else:
                os.makedirs(os.path.dirname(caminho), exist_ok=True)
                with open(caminho, "w") as f:
                    f.write(texto)
    if conferir:
        print("defasados: {}".format(len(defasados)))
        for d in defasados:
            print("  " + d)
        sys.exit(1 if defasados else 0)
    print("sigmaEps = {:.4f}; modelo aplicado a {}".format(sigma_eps(parametros()), " ".join(cens)))


if __name__ == "__main__":
    main()

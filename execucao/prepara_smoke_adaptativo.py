#!/usr/bin/env python3
"""Prepara smoke de 10 s com maxCo 0,95 e acoplamento de passo variavel."""
import argparse
import math
import os
import re
import subprocess

import prepara_smoke_amanhecer


def prepara_pressao_hidrostatica(caso):
    requisitos = (
        ("constant/g", r"\bvalue\s*\(\s*0\s+0\s+-9\.81\s*\)\s*;"),
        ("constant/thermophysicalProperties", r"\bequationOfState\s+perfectGas\s*;"),
        ("constant/thermophysicalProperties", r"\bmolWeight\s+28\.966\s*;"),
        ("constant/thermophysicalProperties", r"\bpRef\s+101325\s*;"),
        ("0/T", r"\binternalField\s+uniform\s+293\.15\s*;"),
        ("0/p", r"\binternalField\s+uniform\s+101325\s*;"),
        ("0/p_rgh", r"\bnorte\s*\{\s*type\s+prghPressure\s*;"
         r"\s*p\s+uniform\s+101325\s*;\s*value\s+uniform\s+101325\s*;\s*\}"),
    )
    if os.path.exists(os.path.join(caso, "constant", "hRef")):
        raise ValueError("perfil hidrostatico requer hRef padrao igual a zero")
    for nome, padrao in requisitos:
        with open(os.path.join(caso, nome)) as arquivo:
            if not re.search(padrao, arquivo.read()):
                raise ValueError("perfil hidrostatico incompativel com " + nome)

    expoente = "9.81 * 28.966 * pos().z() / (8314.46261815324 * 293.15)"
    pressao = "101325 * exp(-{})".format(expoente)
    pressao_reduzida = "{} * (1 + {})".format(pressao, expoente)
    subprocess.check_call(
        ["setExprFields", "-case", caso, "-field", "p", "-expression", pressao])
    subprocess.check_call([
        "foamDictionary", os.path.join(caso, "0", "p_rgh"),
        "-entry", "boundaryField/norte", "-set",
        '{{ type exprFixedValue; valueExpr "{}"; value uniform 101325; }}'.format(
            pressao_reduzida)])


def prepara(base, destino, delta_inicial, max_delta, duracao=10.0, gravacoes=10,
            hidrostatico=False, temperatura_inicial_K=293.15,
            preserva_estado_inicial=False):
    if (not math.isfinite(delta_inicial) or not math.isfinite(max_delta) or
            not 0 < delta_inicial <= max_delta):
        raise ValueError("delta inicial deve ser positivo e nao exceder maxDeltaT")
    if not math.isfinite(duracao) or duracao <= 0 or gravacoes <= 0:
        raise ValueError("duracao e numero de gravacoes devem ser positivos")
    prepara_smoke_amanhecer.prepara(base, destino, temperatura_inicial_K,
                                    preserva_estado_inicial)
    if hidrostatico:
        prepara_pressao_hidrostatica(destino)
    control = os.path.join(destino, "system", "controlDict")
    prepara_smoke_amanhecer.troca(
        control, r"(?m)^(\s*writeControl\s+)timeStep;",
        r"\g<1>adjustableRunTime;", 1)
    prepara_smoke_amanhecer.troca(
        control, r"(?m)^(\s*writeInterval\s+)2;", r"\g<1>1;", 1)
    prepara_smoke_amanhecer.troca(
        control, r"(?m)^(\s*endTime\s+)10;",
        r"\g<1>{:.15g};".format(duracao), 1)
    prepara_smoke_amanhecer.troca(
        control, r"(?m)^(\s*writeInterval\s+)1;",
        r"\g<1>{:.15g};".format(duracao / gravacoes), 1)
    prepara_smoke_amanhecer.troca(
        control, r"(?m)^(\s*deltaT\s+0\.5;)",
        r"\g<1>\nadjustTimeStep yes;\nmaxCo 0.95;\nmaxDeltaT 0.5;", 1)
    prepara_smoke_amanhecer.troca(
        control, r"(?m)^(\s*deltaT\s+)0\.5;", r"\g<1>{};".format(delta_inicial), 1)
    prepara_smoke_amanhecer.troca(
        control, r"(?m)^(\s*maxDeltaT\s+)0\.5;", r"\g<1>{};".format(max_delta), 1)
    with open(os.path.join(os.path.dirname(__file__), "tempo_cfd_adaptativo.inc")) as f:
        codigo = f.read()
    with open(control) as f:
        texto = f.read()
    marcador = "functions\n{"
    if texto.count(marcador) != 1:
        raise ValueError("secao functions ausente ou ambigua")
    texto = texto.replace(marcador, marcador + "\n" + codigo, 1)
    with open(control, "w") as f:
        f.write(texto)
    print("Ensaio adaptativo: maxCo=0,95, delta inicial={}, maxDeltaT={} s, "
          "duracao={} s, gravacoes={}.".format(
              delta_inicial, max_delta, duracao, gravacoes))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base")
    parser.add_argument("destino")
    parser.add_argument("--delta-inicial", type=float, default=0.5)
    parser.add_argument("--max-delta", type=float, default=0.5)
    parser.add_argument("--duracao", type=float, default=10.0)
    parser.add_argument("--gravacoes", type=int, default=10)
    parser.add_argument("--hidrostatico", action="store_true")
    parser.add_argument("--temperatura-inicial", type=float, default=293.15)
    args = parser.parse_args()
    prepara(os.path.abspath(args.base), os.path.abspath(args.destino),
            args.delta_inicial, args.max_delta, args.duracao, args.gravacoes,
            args.hidrostatico, args.temperatura_inicial)


if __name__ == "__main__":
    main()

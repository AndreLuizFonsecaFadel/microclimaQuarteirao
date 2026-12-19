#!/usr/bin/env python3
"""Prepara caso experimental multizona com teto de passo escalonado."""
import argparse
import json
import math
import os
import sys

import prepara_smoke_adaptativo
import prepara_smoke_amanhecer

RAIZ = os.path.normpath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(RAIZ, "termica"))
import gera_quadrantes


def prepara(base, destino, duracao, periodo, gravacoes, hora_inicial=5,
            hidrostatico=True, temperatura_inicial_K=293.15):
    if not math.isfinite(periodo) or periodo <= 0:
        raise ValueError("periodo deve ser positivo")
    if not math.isfinite(duracao) or duracao <= 0 or gravacoes <= 0:
        raise ValueError("duracao e gravacoes devem ser positivas")
    if not 0 <= hora_inicial < 24:
        raise ValueError("hora inicial deve estar entre 0 e 23")
    etapas = max(0, math.ceil(duracao / periodo) - 1)
    teto_final = 0.2 * 1.1 ** etapas
    prepara_smoke_adaptativo.prepara(
        base, destino, 0.1, teto_final, duracao, gravacoes, hidrostatico,
        temperatura_inicial_K, hora_inicial != 5)
    if hora_inicial != 5:
        caminho = os.path.join(destino, "caso_janelas.json")
        with open(caminho) as arquivo:
            caso = json.load(arquivo)
        caso["instante"]["hora_local"] = "{:02d}:00:00".format(hora_inicial)
        with open(caminho, "w") as arquivo:
            json.dump(caso, arquivo, indent=2, sort_keys=True)
            arquivo.write("\n")
        prepara_smoke_amanhecer.troca(
            os.path.join(destino, "constant", "radiationProperties"),
            r"(?m)^(\s*startTime\s+)[^;]+;",
            r"\g<1>{};".format(hora_inicial), 1)
    contrato = gera_quadrantes.gera(destino)
    contrato["quadrantes"]["estado"] = (
        "acoplamento experimental por face; nao validado fisicamente")
    with open(os.path.join(destino, "caso_quadrantes.json"), "x") as arquivo:
        json.dump(contrato, arquivo, indent=2, sort_keys=True)
        arquivo.write("\n")
    control = os.path.join(destino, "system", "controlDict")
    prepara_smoke_amanhecer.troca(
        control, r"(?m)^(\s*writeControl\s+)adjustableRunTime;",
        r"\g<1>runTime;", 1)
    with open(control) as arquivo:
        texto = arquivo.read()
    marcador = "functions\n{"
    if texto.count(marcador) != 1:
        raise ValueError("secao functions ausente ou ambigua")
    funcao = """
    limitePassoQuadrantes
    {{
        type controlePasso;
        libs (libmicroclimaControlePasso);
        tetoInicial 0.2;
        periodo {periodo:.17g};
        fator 1.1;
        intervaloEscrita {intervalo:.17g};
    }}
""".format(periodo=periodo, intervalo=duracao / gravacoes)
    texto = texto.replace(marcador, marcador + "\n" + funcao, 1)
    with open(control, "w") as arquivo:
        arquivo.write(texto)
    print("Preparadas 20 zonas e teto escalonado de passo.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base")
    parser.add_argument("destino")
    parser.add_argument("--duracao", type=float, default=86400)
    parser.add_argument("--periodo", type=float, default=1800)
    parser.add_argument("--gravacoes", type=int, default=300)
    parser.add_argument("--hora-inicial", type=int, default=5,
                        help="hora local inteira; opcao destinada a testes solares")
    parser.add_argument("--sem-hidrostatico", action="store_true",
                        help="preserva a pressao inicial do caso-base")
    parser.add_argument("--temperatura-inicial", type=float, default=293.15)
    args = parser.parse_args()
    prepara(os.path.abspath(args.base), os.path.abspath(args.destino),
            args.duracao, args.periodo, args.gravacoes, args.hora_inicial,
            not args.sem_hidrostatico, args.temperatura_inicial)


if __name__ == "__main__":
    main()

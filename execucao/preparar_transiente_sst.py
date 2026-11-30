#!/usr/bin/env python3
"""Prepara um caso RANS transiente sobre a malha E4 existente."""
import argparse
import math
import os
import re
import shutil
import sys

RAIZ = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
WORKSPACE = os.path.join(RAIZ, "workspace")
FONTES = {
    "kOmegaSST": os.path.join(
        WORKSPACE, "teste_fase7_sst_diagnostico", "E4_kOmegaSST_baseline_4000"),
    "kEpsilon": os.path.join(
        WORKSPACE, "teste_fase7_sst_diagnostico", "E4_kEpsilon_4000"),
}
FIM_PADRAO = "0.5"
DELTA_T = "0.0001"
MAX_DELTA_T = "0.1"
MAX_CO = "0.5"
INTERVALO_ESCRITA_PADRAO = "0.1"
TAREFAS = 8


def substitui_uma_vez(texto, padrao, novo, arquivo):
    atualizado, quantidade = re.subn(padrao, novo, texto, count=1, flags=re.MULTILINE)
    if quantidade != 1:
        raise ValueError("{}: esperado um item para {}.".format(arquivo, padrao))
    return atualizado


def intervalo_bloco(texto, nome, arquivo):
    encontrado = re.search(r"(?m)^{}\s*\{{".format(re.escape(nome)), texto)
    if not encontrado:
        raise ValueError("{}: bloco {} ausente.".format(arquivo, nome))
    inicio = encontrado.start()
    abre = texto.find("{", encontrado.start())
    profundidade = 0
    for fim in range(abre, len(texto)):
        if texto[fim] == "{":
            profundidade += 1
        elif texto[fim] == "}":
            profundidade -= 1
            if profundidade == 0:
                return inicio, fim + 1
    raise ValueError("{}: bloco {} sem fechamento.".format(arquivo, nome))


def substitui_bloco(texto, nome, novo, arquivo):
    inicio, fim = intervalo_bloco(texto, nome, arquivo)
    return texto[:inicio] + novo + texto[fim:]


def remove_bloco(texto, nome, arquivo):
    inicio, fim = intervalo_bloco(texto, nome, arquivo)
    return texto[:inicio] + texto[fim:]


def prepara_control_dict(caso, fim, intervalo_escrita):
    caminho = os.path.join(caso, "system", "controlDict")
    with open(caminho) as arquivo:
        texto = arquivo.read()

    texto = substitui_uma_vez(
        texto, r"^application\s+\S+;", "application     pimpleFoam;", caminho)
    texto = substitui_uma_vez(
        texto, r"^startFrom\s+\S+;", "startFrom       startTime;", caminho)
    texto = substitui_uma_vez(
        texto, r"^endTime\s+[^;]+;", "endTime         {};".format(fim), caminho)
    texto = substitui_uma_vez(
        texto,
        r"^deltaT\s+[^;]+;",
        "deltaT          {};\nadjustTimeStep  yes;\nmaxCo           {};\n"
        "maxDeltaT       {};".format(DELTA_T, MAX_CO, MAX_DELTA_T),
        caminho,
    )
    texto = substitui_uma_vez(
        texto, r"^writeControl\s+\S+;", "writeControl    adjustable;", caminho)
    texto = substitui_uma_vez(
        texto,
        r"^writeInterval\s+[^;]+;",
        "writeInterval   {};".format(intervalo_escrita),
        caminho,
    )
    with open(caminho, "w") as arquivo:
        arquivo.write(texto)


def prepara_schemes(caso, dissipacao):
    caminho = os.path.join(caso, "system", "fvSchemes")
    with open(caminho) as arquivo:
        texto = arquivo.read()
    texto = substitui_uma_vez(
        texto, r"(?m)^(\s*default\s+)steadyState;", r"\1Euler;", caminho)
    if "div(phi,{})".format(dissipacao) not in texto or "div(phi,k)" not in texto:
        raise ValueError(
            "{}: esquemas transientes de k/{} ausentes.".format(caminho, dissipacao))
    with open(caminho, "w") as arquivo:
        arquivo.write(texto)


def prepara_solution(caso, dissipacao):
    caminho = os.path.join(caso, "system", "fvSolution")
    with open(caminho) as arquivo:
        texto = arquivo.read()
    texto = substitui_bloco(
        texto,
        "solvers",
        "solvers\n"
        "{\n"
        "    p\n"
        "    {\n"
        "        solver           GAMG;\n"
        "        smoother         GaussSeidel;\n"
        "        tolerance        1e-8;\n"
        "        relTol           0.01;\n"
        "    }\n"
        "\n"
        "    pFinal\n"
        "    {\n"
        "        $p;\n"
        "        relTol           0;\n"
        "    }\n"
        "\n"
        "    U\n"
        "    {\n"
        "        solver           smoothSolver;\n"
        "        smoother         GaussSeidel;\n"
        "        tolerance        1e-8;\n"
        "        relTol           0.01;\n"
        "    }\n"
        "\n"
        "    UFinal\n"
        "    {\n"
        "        $U;\n"
        "        relTol           0;\n"
        "    }\n"
        "\n"
        "    k\n"
        "    {\n"
        "        $U;\n"
        "    }\n"
        "\n"
        "    kFinal\n"
        "    {\n"
        "        $k;\n"
        "        relTol           0;\n"
        "    }\n"
        "\n"
        "    __DISSIPACAO__\n"
        "    {\n"
        "        $U;\n"
        "    }\n"
        "\n"
        "    __DISSIPACAO__Final\n"
        "    {\n"
        "        $__DISSIPACAO__;\n"
        "        relTol           0;\n"
        "    }\n"
        "}".replace("__DISSIPACAO__", dissipacao),
        caminho,
    )
    texto = substitui_bloco(
        texto,
        "SIMPLE",
        "PIMPLE\n"
        "{\n"
        "    momentumPredictor          yes;\n"
        "    nOuterCorrectors           1;\n"
        "    nCorrectors                2;\n"
        "    nNonOrthogonalCorrectors   1;\n"
        "}",
        caminho,
    )
    texto = remove_bloco(texto, "relaxationFactors", caminho)
    texto = remove_bloco(texto, "cache", caminho)
    with open(caminho, "w") as arquivo:
        arquivo.write(texto)


def grava_decompose_dict(caso):
    texto = """FoamFile
{
    version     2.0;
    format      ascii;
    class       dictionary;
    object      decomposeParDict;
}

numberOfSubdomains 8;
method          scotch;
"""
    caminho = os.path.join(caso, "system", "decomposeParDict")
    with open(caminho, "w") as arquivo:
        arquivo.write(texto)


def valida(caso, fim, intervalo_escrita, modelo):
    dissipacao = "omega" if modelo == "kOmegaSST" else "epsilon"
    obrigatorios = (
        "0/U",
        "0/k",
        "0/p",
        "0/{}".format(dissipacao),
        "constant/polyMesh/boundary",
        "constant/turbulenceProperties",
        "system/controlDict",
        "system/fvSchemes",
        "system/fvSolution",
        "system/decomposeParDict",
    )
    for relativo in obrigatorios:
        caminho = os.path.join(caso, relativo)
        if not os.path.isfile(caminho):
            raise ValueError("arquivo ausente: {}".format(caminho))

    with open(os.path.join(caso, "constant", "turbulenceProperties")) as arquivo:
        if "RASModel        {};".format(modelo) not in arquivo.read():
            raise ValueError("caso de origem nao usa {}".format(modelo))
    with open(os.path.join(caso, "system", "controlDict")) as arquivo:
        control = arquivo.read()
    esperados = (
        "application     pimpleFoam;",
        "startFrom       startTime;",
        "endTime         {};".format(fim),
        "adjustTimeStep  yes;",
        "maxCo           {};".format(MAX_CO),
        "maxDeltaT       {};".format(MAX_DELTA_T),
        "writeControl    adjustable;",
        "writeInterval   {};".format(intervalo_escrita),
        "fields          (U k p {});".format(dissipacao),
    )
    for item in esperados:
        if item not in control:
            raise ValueError("controlDict sem configuracao esperada: {}".format(item))
    with open(os.path.join(caso, "system", "fvSchemes")) as arquivo:
        if not re.search(r"(?m)^\s*default\s+Euler;", arquivo.read()):
            raise ValueError("fvSchemes nao usa Euler no tempo")
    with open(os.path.join(caso, "system", "fvSolution")) as arquivo:
        solution = arquivo.read()
    if "PIMPLE" not in solution or re.search(r"(?m)^SIMPLE\s*\{", solution):
        raise ValueError("fvSolution sem configuracao PIMPLE")
    if not all(item in solution for item in
               ("pFinal", "UFinal", "kFinal", "{}Final".format(dissipacao))):
        raise ValueError("fvSolution sem os solvers finais exigidos por PIMPLE")
    with open(os.path.join(caso, "system", "decomposeParDict")) as arquivo:
        if "numberOfSubdomains 8;" not in arquivo.read():
            raise ValueError("decomposeParDict nao esta configurado para 8 tarefas")


def prepara(destino, fim, intervalo_escrita, modelo):
    try:
        if not math.isfinite(float(fim)) or float(fim) <= 0:
            raise ValueError
        if not math.isfinite(float(intervalo_escrita)) or float(intervalo_escrita) <= 0:
            raise ValueError
    except ValueError:
        raise ValueError("fim e intervalo de escrita devem ser numeros positivos")

    workspace = os.path.realpath(WORKSPACE)
    destino = os.path.realpath(os.path.abspath(destino))
    if os.path.commonpath([workspace, destino]) != workspace or destino == workspace:
        raise ValueError("destino deve ficar dentro de workspace/")
    if os.path.exists(destino):
        raise ValueError("destino ja existe: {}".format(destino))
    fonte = FONTES[modelo]
    dissipacao = "omega" if modelo == "kOmegaSST" else "epsilon"
    if not os.path.isdir(os.path.join(fonte, "0")):
        raise ValueError("caso {} de origem ausente: {}".format(modelo, fonte))

    os.makedirs(os.path.dirname(destino), exist_ok=True)
    os.makedirs(destino)
    for nome in ("0", "constant", "system"):
        shutil.copytree(os.path.join(fonte, nome), os.path.join(destino, nome))

    prepara_control_dict(destino, fim, intervalo_escrita)
    prepara_schemes(destino, dissipacao)
    prepara_solution(destino, dissipacao)
    grava_decompose_dict(destino)
    open(os.path.join(destino, "case.foam"), "w").close()
    valida(destino, fim, intervalo_escrita, modelo)
    print(
        "{}: pimpleFoam, {}, endTime={} s, maxCo={}, "
        "maxDeltaT={} s, escrita={} s, tarefas={}".format(
            destino, modelo, fim, MAX_CO, MAX_DELTA_T, intervalo_escrita, TAREFAS)
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destino", help="novo caso dentro de workspace/")
    parser.add_argument(
        "--modelo", choices=("kOmegaSST", "kEpsilon"), default="kOmegaSST",
        help="modelo RAS da fonte estacionaria (padrao: kOmegaSST)")
    parser.add_argument("--fim", default=FIM_PADRAO, help="tempo fisico final em segundos")
    parser.add_argument(
        "--intervalo-escrita",
        default=INTERVALO_ESCRITA_PADRAO,
        help="intervalo entre gravacoes dos campos em segundos",
    )
    args = parser.parse_args()
    try:
        prepara(args.destino, args.fim, args.intervalo_escrita, args.modelo)
    except (IOError, OSError, ValueError) as erro:
        sys.exit("ERRO: {}".format(erro))


if __name__ == "__main__":
    main()

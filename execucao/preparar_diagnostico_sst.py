#!/usr/bin/env python3
"""Cria casos SST isolados; ative o ambiente v2606 antes de preparar."""
import json
import math
import os
import re
import shutil
import subprocess
import sys

RAIZ = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
FONTE = os.path.join(RAIZ, "workspace", "teste_fase7", "E4_kOmegaSST")
FONTE_KEPSILON = os.path.join(
    RAIZ, "familias", "quarteirao", "cenarios", "E4", "constant",
    "turbulenceProperties")


def le_parametros():
    caminho = os.path.join(RAIZ, "fisica", "parametros_fisicos.json")
    with open(caminho) as arquivo:
        dados = json.load(arquivo)
    return {chave: item["valor"] for chave, item in dados["parametros"].items()}


def grava_omega_perfil(caso, parametros):
    kappa = parametros["kappa"]
    cmu = parametros["Cmu"]
    z0 = parametros["z0_m"]
    deslocamento = parametros["d_m"]
    zref = parametros["Zref_m"]
    uref = parametros["Uref_m_s"]
    ustar = kappa * uref / math.log((zref - deslocamento + z0) / z0)
    fator = ustar / (math.sqrt(cmu) * kappa)
    expressao = "{:.12g} / (pos().z() - {:.12g} + {:.12g})".format(
        fator, deslocamento, z0)
    dicionario = """FoamFile
{{
    version     2.0;
    format      ascii;
    class       dictionary;
    object      setExprFieldsDict;
}}

expressions
(
    omega
    {{
        field       omega;
        dimensions  [0 0 -1 0 0 0 0];
        keepPatches true;
        expression
        #{{ {expressao} #}};
    }}
);
""".format(expressao=expressao)

    pasta_system = os.path.join(caso, "system")
    caminho_dict = os.path.join(pasta_system, "setExprFieldsDict")
    with open(caminho_dict, "w") as arquivo:
        arquivo.write(dicionario)

    log = open(os.path.join(caso, "log.setExprFields"), "w")
    try:
        subprocess.check_call(
            ["setExprFields", "-case", caso, "-time", "0", "-dict", caminho_dict],
            stdout=log,
            stderr=subprocess.STDOUT,
        )
    finally:
        log.close()

    caminho_omega = os.path.join(caso, "0", "omega")
    with open(caminho_omega) as arquivo:
        texto = arquivo.read()
    if not re.search(r"internalField\s+nonuniform\s+List<scalar>", texto):
        raise ValueError("setExprFields nao gravou omega como campo nao uniforme")


def reduz_relaxacao_omega(caso):
    caminho = os.path.join(caso, "system", "fvSolution")
    with open(caminho) as arquivo:
        texto = arquivo.read()
    padrao = r'(?m)^\s*"\(k\|epsilon\|omega\)"\s+0\.7;\s*$'
    substituicao = '        "(k|epsilon)"        0.7;\n        omega                 0.3;'
    texto, quantidade = re.subn(padrao, substituicao, texto)
    if quantidade != 1:
        raise ValueError("fvSolution sem fator conjunto unico de k, epsilon e omega")
    with open(caminho, "w") as arquivo:
        arquivo.write(texto)


def aplica_kepsilon(caso):
    if not os.path.isfile(FONTE_KEPSILON):
        raise ValueError("modelo kEpsilon canonico ausente: {}".format(FONTE_KEPSILON))
    destino_modelo = os.path.join(caso, "constant", "turbulenceProperties")
    shutil.copyfile(FONTE_KEPSILON, destino_modelo)

    caminho = os.path.join(caso, "system", "controlDict")
    with open(caminho) as arquivo:
        texto = arquivo.read()
    texto, quantidade = re.subn(
        r"fields\s+\(U k p omega\);",
        "fields          (U k p epsilon);",
        texto,
    )
    if quantidade != 1:
        raise ValueError("controlDict sem lista unica de sondas SST")
    with open(caminho, "w") as arquivo:
        arquivo.write(texto)


def prepara(tipo, destino, end_time):
    workspace = os.path.realpath(os.path.join(RAIZ, "workspace"))
    destino = os.path.realpath(os.path.abspath(destino))
    if os.path.commonpath([workspace, destino]) != workspace or destino == workspace:
        raise ValueError("destino deve ficar dentro de workspace/")
    if os.path.exists(destino):
        raise ValueError("destino ja existe: {}".format(destino))
    if tipo not in ("baseline", "omega-perfil", "omega-relaxacao", "kepsilon"):
        raise ValueError(
            "tipo deve ser baseline, omega-perfil, omega-relaxacao ou kepsilon")
    if end_time not in (2000, 4000):
        raise ValueError("endTime deve ser 2000 ou 4000")

    for nome in ("0", "constant", "system"):
        origem = os.path.join(FONTE, nome)
        if not os.path.isdir(origem):
            raise ValueError("entrada ausente: {}".format(origem))

    os.makedirs(os.path.dirname(destino), exist_ok=True)
    os.makedirs(destino)
    for nome in ("0", "constant", "system"):
        shutil.copytree(os.path.join(FONTE, nome), os.path.join(destino, nome))

    control_dict = os.path.join(destino, "system", "controlDict")
    with open(control_dict) as arquivo:
        texto = arquivo.read()
    texto, quantidade = re.subn(
        r"(?m)^endTime\s+[^;]+;",
        "endTime         {};".format(end_time),
        texto,
    )
    if quantidade != 1 or not re.search(r"(?m)^startFrom\s+latestTime;", texto):
        raise ValueError("controlDict sem endTime unico ou startFrom latestTime")
    with open(control_dict, "w") as arquivo:
        arquivo.write(texto)

    if tipo == "omega-perfil":
        grava_omega_perfil(destino, le_parametros())
    elif tipo == "omega-relaxacao":
        reduz_relaxacao_omega(destino)
    elif tipo == "kepsilon":
        aplica_kepsilon(destino)

    open(os.path.join(destino, "case.foam"), "w").close()
    print("{}: tipo={} endTime={} tarefas=8".format(destino, tipo, end_time))


def main():
    if len(sys.argv) != 4:
        sys.exit(
            "uso: python3 execucao/preparar_diagnostico_sst.py "
            "<baseline|omega-perfil|omega-relaxacao|kepsilon> "
            "<destino> <2000|4000>"
        )
    try:
        prepara(sys.argv[1], sys.argv[2], int(sys.argv[3]))
    except (IOError, OSError, ValueError, subprocess.CalledProcessError) as erro:
        sys.exit("ERRO: {}".format(erro))


if __name__ == "__main__":
    main()

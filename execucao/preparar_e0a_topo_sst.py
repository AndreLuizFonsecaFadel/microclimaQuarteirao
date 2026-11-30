#!/usr/bin/env python3
"""Prepara E0a transiente SST com perfis para diagnosticar o topo."""
import argparse
import os
import shutil
import sys

import preparar_fase7 as fase7
import preparar_transiente_sst as transiente

FONTE = os.path.join(
    fase7.RAIZ, "workspace", "teste_fase6_comparacao", "E0a_perfil"
)
ALTURAS = (1.5, 3.5, 5.5, 10.5, 20.5, 30.5, 40.5)
POSICOES = (-40.0, 0.5, 80.0)


def prepara(destino, topo):
    destino = os.path.realpath(os.path.abspath(destino))
    workspace = os.path.realpath(transiente.WORKSPACE)
    if os.path.commonpath([workspace, destino]) != workspace or destino == workspace:
        raise ValueError("destino deve ficar dentro de workspace/")
    if os.path.exists(destino):
        raise ValueError("destino ja existe: {}".format(destino))
    for nome in ("0", "constant", "system"):
        if not os.path.isdir(os.path.join(FONTE, nome)):
            raise ValueError("entrada ausente: {}".format(os.path.join(FONTE, nome)))

    os.makedirs(destino)
    for nome in ("0", "constant", "system"):
        shutil.copytree(os.path.join(FONTE, nome), os.path.join(destino, nome))

    parametros, _ = fase7.carrega_parametros()
    fase7.aplica_komega(destino, parametros)
    transiente.prepara_control_dict(destino, "60", "1")
    transiente.prepara_schemes(destino)
    transiente.prepara_solution(destino)
    transiente.grava_decompose_dict(destino)

    caminho = os.path.join(destino, "0", "nut")
    texto = fase7.le_texto(caminho)
    texto = fase7.substitui_uma_vez(
        texto, "topo    { type calculated; value uniform 0; }",
        "topo    { type zeroGradient; }", caminho)
    fase7.grava(caminho, texto)

    if topo == "slip":
        caminho = os.path.join(destino, "0", "U")
        texto = fase7.le_texto(caminho)
        inicio, fim = transiente.intervalo_bloco(texto, "    topo", caminho)
        original = texto[inicio:fim]
        if "type            fixedShearStress;" not in original:
            raise ValueError("contorno de U no topo nao e fixedShearStress")
        fase7.grava(caminho, texto[:inicio] + "    topo { type slip; }" + texto[fim:])

    pontos = "\n".join(
        "            (0.5 {} {})".format(y, z)
        for y in POSICOES for z in ALTURAS
    )
    bloco = """    perfis
    {{
        type            probes;
        libs            (sampling);
        fields          (U k omega nut);
        interpolationScheme cellPoint;
        writeControl    timeStep;
        writeInterval   1;
        probeLocations
        (
{}
        );
    }}

    minMax""".format(pontos)
    caminho = os.path.join(destino, "system", "controlDict")
    texto = fase7.le_texto(caminho)
    texto = fase7.substitui_uma_vez(texto, "    minMax", bloco, caminho)
    fase7.grava(caminho, texto)
    open(os.path.join(destino, "case.foam"), "w").close()
    transiente.valida(destino, "60", "1")
    print("{}: E0a SST, topo={}, 60 s, 21 sondas de perfil".format(destino, topo))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destino")
    parser.add_argument("--topo", choices=("fixedShearStress", "slip"),
                        default="fixedShearStress")
    args = parser.parse_args()
    try:
        prepara(args.destino, args.topo)
    except (OSError, ValueError) as erro:
        sys.exit("ERRO: {}".format(erro))


if __name__ == "__main__":
    main()

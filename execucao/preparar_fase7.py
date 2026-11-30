#!/usr/bin/env python3
"""Prepara as quatro sensibilidades E4 do escopo D64 a partir do baseline aceito."""
import json
import math
import os
import re
import subprocess
import sys

RAIZ = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
PREPARAR = os.path.join(RAIZ, "execucao", "preparar_rodada.sh")
BASELINE_E4 = os.path.join(RAIZ, "workspace", "teste_fase6_comparacao", "E4_perfil")
ITERACOES = 2000
ESCRITA = 500
TAREFAS = 8


def le_texto(caminho):
    with open(caminho) as arquivo:
        return arquivo.read()


def grava(caminho, texto):
    with open(caminho, "w") as arquivo:
        arquivo.write(texto)


def substitui_uma_vez(texto, antigo, novo, caminho):
    quantidade = texto.count(antigo)
    if quantidade != 1:
        raise ValueError("{}: esperado um trecho, encontrados {}".format(caminho, quantidade))
    return texto.replace(antigo, novo)


def carrega_parametros():
    with open(os.path.join(RAIZ, "fisica", "parametros_fisicos.json")) as arquivo:
        dados = json.load(arquivo)
    parametros = {chave: item["valor"] for chave, item in dados["parametros"].items()}
    with open(os.path.join(RAIZ, "fisica", "perfil_referencia.json")) as arquivo:
        perfil = json.load(arquivo)
    if perfil.get("entrada") != parametros:
        raise ValueError("perfil_referencia.json defasado; rode fisica/perfil_vento.py")
    return parametros, perfil


def prepara_base(destino):
    if not os.path.isdir(os.path.join(BASELINE_E4, "0")):
        raise ValueError("baseline E4 da Fase 6 ausente: {}".format(BASELINE_E4))
    ambiente = os.environ.copy()
    ambiente["CONDICOES"] = BASELINE_E4
    subprocess.check_call([
        "/bin/bash", PREPARAR, "E4", destino,
        str(ITERACOES), str(ESCRITA), str(TAREFAS)
    ], env=ambiente)


def aplica_rugosidade(caso, z0, parametros):
    caminho = os.path.join(caso, "0", "nut")
    texto = le_texto(caminho)
    antigo = '    "(casa_.*|rua_asfalto|calcada|garagem_.*)" { type nutkWallFunction; value uniform 0; }\n'
    novo = (
        "    rua_asfalto\n"
        "    {{\n"
        "        type            atmNutkWallFunction;\n"
        "        kappa           {kappa};\n"
        "        Cmu             {Cmu};\n"
        "        z0              uniform {z0};\n"
        "        value           uniform 0;\n"
        "    }}\n"
        '    "(casa_.*|calcada|garagem_.*)" {{ type nutkWallFunction; value uniform 0; }}\n'
    ).format(kappa=parametros["kappa"], Cmu=parametros["Cmu"], z0=z0)
    grava(caminho, substitui_uma_vez(texto, antigo, novo, caminho))


def campo_omega(valor_inicial):
    texto = """FoamFile
{
    version     2.0;
    format      ascii;
    class       volScalarField;
    object      omega;
}

dimensions      [0 0 -1 0 0 0 0];
internalField   uniform 0.001;

boundaryField
{
    #include "include/ABLConditions"

    sul
    {
        type            atmBoundaryLayerInletOmega;
        #include        "include/ABLConditions"
        value           uniform 0;
    }
    norte
    {
        type            inletOutlet;
        inletValue      $internalField;
        value           $internalField;
    }
    topo { type zeroGradient; }
    "(oeste|leste)" { type symmetry; }
    terreno_grama
    {
        type            omegaWallFunction;
        Cmu             $Cmu;
        kappa           $kappa;
        value           $internalField;
    }
    "(casa_.*|rua_asfalto|calcada|garagem_.*)"
    {
        type            omegaWallFunction;
        Cmu             $Cmu;
        kappa           $kappa;
        value           $internalField;
    }
}
"""
    return substitui_uma_vez(
        texto,
        "internalField   uniform 0.001;",
        "internalField   uniform {:.12g};".format(valor_inicial),
        "0/omega")


def aplica_komega(caso, parametros):
    turbulence = """FoamFile
{
    version     2.0;
    format      ascii;
    class       dictionary;
    object      turbulenceProperties;
}

simulationType  RAS;

RAS
{
    RASModel        kOmegaSST;
    turbulence      on;
    printCoeffs     on;
}
"""
    grava(os.path.join(caso, "constant", "turbulenceProperties"), turbulence)

    caminho = os.path.join(caso, "system", "fvSchemes")
    texto = le_texto(caminho)
    texto = substitui_uma_vez(
        texto,
        "    div(phi,epsilon)    $turbulence;\n",
        "    div(phi,epsilon)    $turbulence;\n"
        "    div(phi,omega)      $turbulence;\n",
        caminho)
    grava(caminho, texto)

    caminho = os.path.join(caso, "system", "fvSolution")
    texto = le_texto(caminho)
    texto = substitui_uma_vez(texto, '"(U|k|epsilon)"', '"(U|k|epsilon|omega)"', caminho)
    texto = substitui_uma_vez(texto, '"(k|epsilon)"', '"(k|epsilon|omega)"', caminho)
    grava(caminho, texto)

    caminho = os.path.join(caso, "system", "controlDict")
    texto = le_texto(caminho)
    texto = substitui_uma_vez(texto, "fields          (U k p);", "fields          (U k p omega);", caminho)
    grava(caminho, texto)

    z0 = parametros["z0_m"]
    deslocamento = parametros["d_m"]
    kappa = parametros["kappa"]
    zref = parametros["Zref_m"]
    uref = parametros["Uref_m_s"]
    ustar = kappa * uref / math.log((zref - deslocamento + z0) / z0)
    omega_ref = ustar / (
        math.sqrt(parametros["Cmu"]) * kappa * (zref - deslocamento + z0))
    caminho = os.path.join(caso, "0", "omega")
    grava(caminho, campo_omega(omega_ref))


def bloco_patche(texto, nome):
    inicio = texto.find("\n    " + nome + "\n")
    if inicio < 0:
        raise ValueError("patch {} ausente em constant/polyMesh/boundary".format(nome))
    inicio = texto.find("{", inicio)
    profundidade = 0
    for fim in range(inicio, len(texto)):
        if texto[fim] == "{":
            profundidade += 1
        elif texto[fim] == "}":
            profundidade -= 1
            if profundidade == 0:
                return texto[inicio:fim + 1]
    raise ValueError("bloco de patch {} sem fechamento".format(nome))


def contorno_lateral(texto, tipo, caminho):
    regex = '"(oeste|leste)" { type symmetry; }'
    if texto.count(regex) == 1:
        return texto.replace(regex, '"(oeste|leste)" { type ' + tipo + '; }')
    for nome in ("oeste", "leste"):
        bloco = bloco_patche(texto, nome)
        alterado = substitui_uma_vez(
            bloco, "type            symmetry;", "type            " + tipo + ";", caminho)
        texto = texto.replace(bloco, alterado, 1)
    return texto


def aplica_slip(caso):
    dict_change = """FoamFile
{
    version     2.0;
    format      ascii;
    class       dictionary;
    object      changeDictionaryDict;
}

boundary
{
    oeste { type patch; inGroups List<word> 0(); }
    leste { type patch; inGroups List<word> 0(); }
}
"""
    grava(os.path.join(caso, "system", "changeDictionaryDict"), dict_change)
    for campo in ("U", "p", "k", "epsilon", "nut"):
        caminho = os.path.join(caso, "0", campo)
        texto = le_texto(caminho)
        tipo = "slip" if campo == "U" else "zeroGradient"
        grava(caminho, contorno_lateral(texto, tipo, caminho))

    caminho = os.path.join(caso, "constant", "polyMesh", "boundary")
    texto = le_texto(caminho)
    for nome in ("oeste", "leste"):
        bloco = bloco_patche(texto, nome)
        alterado = substitui_uma_vez(
            bloco, "type            symmetry;", "type            patch;", caminho)
        alterado = substitui_uma_vez(
            alterado, "inGroups        List<word> 1(symmetry);",
            "inGroups        List<word> 0();", caminho)
        texto = texto.replace(bloco, alterado, 1)
    grava(caminho, texto)
    for nome in ("oeste", "leste"):
        bloco = bloco_patche(texto, nome)
        if "type            patch;" not in bloco or "symmetry" in bloco:
            raise ValueError("{} nao foi convertido para patch generico".format(nome))
    for campo in ("U", "p", "k", "epsilon", "nut"):
        esperado = "slip" if campo == "U" else "zeroGradient"
        if not re.search(r"\btype\s+" + esperado + r";",
                         le_texto(os.path.join(caso, "0", campo))):
            raise ValueError("contorno lateral inesperado em 0/{}".format(campo))


def valida_caso(caso):
    dicionarios = [
        "0/U", "0/p", "0/k", "0/epsilon", "0/nut",
        "constant/turbulenceProperties", "system/controlDict",
        "system/fvSchemes", "system/fvSolution",
        "constant/polyMesh/boundary",
    ]
    if os.path.isfile(os.path.join(caso, "0", "omega")):
        dicionarios.append("0/omega")
    for relativo in dicionarios:
        caminho = os.path.join(caso, relativo)
        texto = le_texto(caminho)
        if texto.count("{") != texto.count("}"):
            raise ValueError("{}: chaves desbalanceadas".format(caminho))
    if not os.path.isfile(os.path.join(caso, "case.foam")):
        raise ValueError("{}: case.foam ausente".format(caso))
    decompose = le_texto(os.path.join(caso, "system", "decomposeParDict"))
    if "numberOfSubdomains 8;" not in decompose:
        raise ValueError("{}: numero de subdominios inesperado".format(caso))
    modelo = le_texto(os.path.join(caso, "constant", "turbulenceProperties"))
    if os.path.basename(caso) == "E4_kOmegaSST":
        if "RASModel        kOmegaSST;" not in modelo:
            raise ValueError("{}: kOmegaSST ausente".format(caso))
        if "div(phi,omega)" not in le_texto(os.path.join(caso, "system", "fvSchemes")):
            raise ValueError("{}: esquema de omega ausente".format(caso))
        if '"(U|k|epsilon|omega)"' not in le_texto(os.path.join(caso, "system", "fvSolution")):
            raise ValueError("{}: solver de omega ausente".format(caso))
    if os.path.basename(caso) == "E4_lateral_slip":
        if not re.search(r"\btype\s+slip;",
                         le_texto(os.path.join(caso, "0", "U"))):
            raise ValueError("{}: condicao slip ausente em U".format(caso))
    if os.path.basename(caso) in ("E4_rua_z0p001", "E4_rua_z0p05"):
        if "atmNutkWallFunction" not in le_texto(os.path.join(caso, "0", "nut")):
            raise ValueError("{}: contorno de rugosidade ausente".format(caso))


def main():
    if len(sys.argv) != 2:
        sys.exit("uso: python3 execucao/preparar_fase7.py <diretorio-novo-em-workspace>")
    workspace = os.path.realpath(os.path.join(RAIZ, "workspace"))
    destino = os.path.realpath(os.path.abspath(sys.argv[1]))
    if os.path.commonpath([workspace, destino]) != workspace or destino == workspace:
        sys.exit("ERRO: o destino precisa ser uma pasta nova dentro de workspace/")
    if os.path.exists(destino):
        sys.exit("ERRO: destino ja existe: {}".format(destino))

    parametros, _ = carrega_parametros()
    os.makedirs(destino)
    variacoes = (
        ("E4_rua_z0p001", "rugosidade", 0.001),
        ("E4_rua_z0p05", "rugosidade", 0.05),
        ("E4_kOmegaSST", "kOmegaSST", None),
        ("E4_lateral_slip", "slip", None),
    )
    preparados = []
    for nome, tipo, valor in variacoes:
        caso = os.path.join(destino, nome)
        prepara_base(caso)
        if tipo == "rugosidade":
            aplica_rugosidade(caso, valor, parametros)
        elif tipo == "kOmegaSST":
            aplica_komega(caso, parametros)
        elif tipo == "slip":
            aplica_slip(caso)
        valida_caso(caso)
        preparados.append(caso)

    print("casos preparados e verificacoes estruturais concluidas:")
    for caso in preparados:
        print("  " + caso)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Prepara caso novo de 20 zonas e CFD completo sobre malha CAD E4."""
import argparse
import json
import math
import os
import re
import shutil
import subprocess
import sys

import prepara_quadrantes_adaptativo

RAIZ = os.path.normpath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(RAIZ, "termica"))
sys.path.insert(0, os.path.join(RAIZ, "malha"))
import adapta_quadrantes_cad
import confere_malha


def escreve_json(caminho, dados):
    with open(caminho, "w") as arquivo:
        json.dump(dados, arquivo, indent=2, sort_keys=True)
        arquivo.write("\n")


def adiciona_patches(caminho):
    with open(caminho) as arquivo:
        texto = arquivo.read()
    for casa in "ABC":
        origem = "casa_{}_telhado_leste".format(casa)
        destino = "casa_{}_telhado_cumeeira".format(casa)
        padrao = r"(?m)^[ \t]*" + origem + r"\s*\n[ \t]*\{[^{}]*\}"
        encontrados = list(re.finditer(padrao, texto))
        if len(encontrados) != 1 or destino in texto:
            raise ValueError("campo sem patch de referencia unico: " + caminho)
        bloco = encontrados[0].group().replace(origem, destino, 1)
        texto = texto[:encontrados[0].end()] + "\n" + bloco + texto[encontrados[0].end():]
    with open(caminho, "w") as arquivo:
        arquivo.write(texto)


def expande_patches(caminho, patches_malha):
    """Troca o bloco de cada patch ``casa_*`` ausente da malha por um bloco por
    sub-patch da superficie-zona (``<patch>__...``), com a mesma condicao."""
    with open(caminho) as arquivo:
        texto = arquivo.read()
    presentes = set(patches_malha)

    def troca(m):
        nome = m.group(1)
        if nome in presentes:
            return m.group()
        filhos = sorted(p for p in presentes if p.startswith(nome + "__"))
        if not filhos:
            return m.group()
        return "\n".join(m.group().replace(nome, filho, 1) for filho in filhos)

    novo = re.sub(r"(?m)^    (casa_\S+)[ \t]*\n[ \t]*\{[^{}]*\}", troca, texto)
    with open(caminho, "w") as arquivo:
        arquivo.write(novo)


def expande_medias(controle, patches_malha):
    """Cada functionObject ``media_<patch>`` de patch ausente da malha vira um
    por sub-patch da superficie-zona; patch inexistente continua erro do solver."""
    with open(controle) as arquivo:
        texto = arquivo.read()
    presentes = set(patches_malha)

    def troca(m):
        nome = m.group(1)
        filhos = sorted(p for p in presentes if p.startswith(nome + "__"))
        if nome in presentes or not filhos:
            return m.group()
        return "\n".join(m.group().replace(nome, filho) for filho in filhos)

    novo = re.sub(r"(?m)^    media_(\S+)[ \t]*\n[ \t]*\{[^{}]*\}", troca, texto)
    with open(controle, "w") as arquivo:
        arquivo.write(novo)


def prepara_base(modelo, malha, destino):
    if os.path.exists(destino):
        raise ValueError("destino ja existe: " + destino)
    os.makedirs(destino)
    shutil.copytree(os.path.join(modelo, "0"), os.path.join(destino, "0"))
    shutil.copytree(os.path.join(modelo, "system"), os.path.join(destino, "system"))
    shutil.copytree(os.path.join(modelo, "constant"), os.path.join(destino, "constant"),
                    ignore=shutil.ignore_patterns("polyMesh"))
    shutil.copytree(os.path.join(malha, "constant", "polyMesh"),
                    os.path.join(destino, "constant", "polyMesh"))
    with open(os.path.join(modelo, "caso_janelas.json")) as arquivo:
        contrato = json.load(arquivo)
    adapta_quadrantes_cad.acrescenta_cumeeiras(contrato)
    escreve_json(os.path.join(destino, "caso_janelas.json"), contrato)
    for nome, valor in (("U", "(0 0 0)"), ("epsilon", "2.43e-05")):
        caminho = os.path.join(destino, "0", nome)
        with open(caminho) as arquivo:
            texto = arquivo.read()
        texto, n = re.subn(r"internalField\s+nonuniform\s+List<[^>]+>\s+\d+\s*\(.*?\)\s*;",
                           "internalField uniform " + valor + ";", texto, count=1,
                           flags=re.S)
        if n != 1 or "nonuniform" in texto:
            raise ValueError("campo inicial nao uniforme inesperado: " + caminho)
        with open(caminho, "w") as arquivo:
            arquivo.write(texto)
    patches_malha = [p for p, _, n in confere_malha.le_boundary(
        os.path.join(destino, "constant", "polyMesh"))]
    if any("__" in p for p in patches_malha):
        for nome in ("U", "k", "epsilon", "T"):
            expande_patches(os.path.join(destino, "0", nome), patches_malha)
    for nome in ("U", "k", "epsilon", "T"):
        adiciona_patches(os.path.join(destino, "0", nome))
    dicionario = os.path.join(destino, "system", "changeDictionaryDict")
    with open(dicionario, "w") as arquivo:
        arquivo.write('''FoamFile
{
    version 2.0;
    format ascii;
    class dictionary;
    object changeDictionaryDict;
}
boundary
{
    "casa_.*" { type wall; inGroups (casasCoupled wall); }
    "(terreno_grama|rua_asfalto|calcada|garagem_.*)"
    { type wall; inGroups (wall); }
    "(oeste|leste)" { type symmetry; }
}
''')
    subprocess.check_call(["changeDictionary", "-case", destino, "-constant"])


def prepara(modelo, malha, base, destino, duracao, periodo, gravacoes, hora,
            teto_inicial=0.2, turbulencia_upwind=False, correcao_limitada=False):
    if not math.isfinite(teto_inicial) or teto_inicial <= 0:
        raise ValueError("teto inicial deve ser positivo e finito")
    prepara_base(modelo, malha, base)
    prepara_quadrantes_adaptativo.prepara(
        base, destino, duracao, periodo, gravacoes, hora)
    if teto_inicial != 0.2:
        control = os.path.join(destino, "system", "controlDict")
        with open(control) as arquivo:
            texto = arquivo.read()
        valores = {"deltaT": min(0.1, teto_inicial),
                   "maxDeltaT": teto_inicial * 1.1 ** max(0, math.ceil(duracao / periodo) - 1),
                   "tetoInicial": teto_inicial}
        for chave, valor in valores.items():
            texto, n = re.subn(r"(?m)^([ \t]*" + chave + r"\s+)[^;]+;",
                               r"\g<1>{:.17g};".format(valor), texto)
            if n != 1:
                raise ValueError("entrada de controle ausente ou ambigua: " + chave)
        with open(control, "w") as arquivo:
            arquivo.write(texto)
    if turbulencia_upwind or correcao_limitada:
        esquemas = os.path.join(destino, "system", "fvSchemes")
        with open(esquemas) as arquivo:
            texto = arquivo.read()
        if turbulencia_upwind:
            texto, n = re.subn(r"(?m)^(\s*turbulence\s+)bounded Gauss limitedLinear 1;",
                               r"\g<1>bounded Gauss upwind;", texto)
            if n != 1:
                raise ValueError("esquema de turbulencia ausente ou ambiguo")
        if correcao_limitada:
            for antigo, novo in (("Gauss linear corrected", "Gauss linear limited 0.33"),
                                 ("default corrected", "default limited 0.33")):
                if texto.count(antigo) != 1:
                    raise ValueError("correcao nao ortogonal ausente ou ambigua")
                texto = texto.replace(antigo, novo, 1)
        with open(esquemas, "w") as arquivo:
            arquivo.write(texto)
    caminho = os.path.join(destino, "caso_quadrantes.json")
    with open(caminho) as arquivo:
        contrato = json.load(arquivo)
    adapta_quadrantes_cad.adapta(contrato)
    expande_medias(os.path.join(destino, "system", "controlDict"), [
        p for p, _, _ in confere_malha.le_boundary(
            os.path.join(destino, "constant", "polyMesh"))])
    patches = {p for p, _, n in confere_malha.le_boundary(
        os.path.join(destino, "constant", "polyMesh"))
        if p.startswith("casa_") and n}
    vinculados = {c["patch_cfd"] for casa in contrato["casas"]
                  for zona in casa["zonas"] for c in zona["componentes"]
                  if "patch_cfd" in c}
    if patches != vinculados:
        raise ValueError("patches termicos divergentes: faltam {}; extras {}".format(
            sorted(patches - vinculados), sorted(vinculados - patches)))
    adapta_quadrantes_cad.valida_vinculos(contrato)
    escreve_json(caminho, contrato)
    subprocess.check_call([sys.executable, os.path.join(
        RAIZ, "microclimaQuarteiraoCpp", "execucao", "converte_caso_para_cpp.py"),
        destino])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("modelo")
    parser.add_argument("malha")
    parser.add_argument("base")
    parser.add_argument("destino")
    parser.add_argument("--duracao", type=float, default=86400)
    parser.add_argument("--periodo", type=float, default=1800)
    parser.add_argument("--gravacoes", type=int, default=300)
    parser.add_argument("--hora-inicial", type=int, default=5)
    parser.add_argument("--teto-inicial", type=float, default=0.2)
    parser.add_argument("--turbulencia-upwind", action="store_true")
    parser.add_argument("--correcao-limitada", action="store_true")
    args = parser.parse_args()
    prepara(*(os.path.abspath(p) for p in (args.modelo, args.malha, args.base, args.destino)),
            duracao=args.duracao, periodo=args.periodo, gravacoes=args.gravacoes,
            hora=args.hora_inicial, teto_inicial=args.teto_inicial,
            turbulencia_upwind=args.turbulencia_upwind,
            correcao_limitada=args.correcao_limitada)


if __name__ == "__main__":
    main()

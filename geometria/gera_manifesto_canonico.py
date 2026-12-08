#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Gera o manifesto comum da geometria E4 e do contrato termico.

O manifesto preserva IDs estaveis; grupos fisicos SALOME e patches OpenFOAM
sao vinculos substituiveis. Areas e numero de faces nao entram aqui: sao
medidos pelo extrator no artefato de malha.
"""
from __future__ import print_function

import json
import os
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
CPP = os.path.join(RAIZ, "microclimaQuarteiraoCpp", "execucao")
sys.path.insert(0, CPP)
import valida_rede_multizona as valida
import valida_arquitetura_e4 as arquitetura

BASE = os.path.join(AQUI, "salome_tetra", "contrato_d93_salome.json")
SAIDA_PADRAO = os.path.join(AQUI, "manifestos", "E4_salome_cumeeira1m.json")

CONTEXTO = (
    ("fronteira-oeste", "fronteira_dominio", "oeste"),
    ("fronteira-sul", "fronteira_dominio", "sul"),
    ("fronteira-topo", "fronteira_dominio", "topo"),
    ("fronteira-norte", "fronteira_dominio", "norte"),
    ("fronteira-leste", "fronteira_dominio", "leste"),
    ("terreno-grama", "terreno", "terreno_grama"),
    ("garagem-a", "garagem", "garagem_A"),
    ("garagem-b", "garagem", "garagem_B"),
    ("garagem-c", "garagem", "garagem_C"),
    ("garagem-d", "garagem", "garagem_D"),
    ("calcada", "calcada", "calcada"),
    ("rua-asfalto", "rua", "rua_asfalto")
)


def texto_canonico(dados):
    return json.dumps(dados, ensure_ascii=True, indent=2, sort_keys=True) + "\n"


def retangulos_das_zonas_por_piso(arquitetura_dados):
    por_piso = {}
    for edificio in arquitetura_dados["edificios"]:
        for apartamento in edificio["apartamentos"]:
            for piso in apartamento["pisos"]:
                por_piso[piso["id"]] = [
                    (zona["id"], zona["retangulo_local_m"])
                    for zona in piso["zonas"]
                ]
    return por_piso


def zonas_sobrepostas(por_piso, piso_id, retangulo):
    x0, y0, x1, y1 = retangulo
    zonas = []
    for ident, zona in por_piso[piso_id]:
        zx0, zy0, zx1, zy1 = zona
        area = (min(x1, zx1) - max(x0, zx0)) * (min(y1, zy1) - max(y0, zy0))
        if area > 1e-12:
            zonas.append(ident)
    return sorted(zonas)


def gera():
    with open(BASE) as arquivo:
        dados = json.load(arquivo)
    arquitetura_dados, internas = arquitetura.carrega()
    with open(os.path.join(AQUI, "parametros.json")) as arquivo:
        parametros = json.load(arquivo)["parametros"]
    largura = parametros["casa_largura_m"]["valor"]
    profundidade = parametros["casa_profundidade_m"]["valor"]
    largura_cumeeira = 1.0
    meia_cumeeira = largura_cumeeira / 2.0
    if largura_cumeeira <= 0 or largura_cumeeira >= largura:
        raise ValueError("largura da cumeeira deve ser positiva e menor que a casa")
    zonas_por_piso = retangulos_das_zonas_por_piso(arquitetura_dados)
    dados["id"] = "rede:e4-salome-cumeeira1m"
    dados["origem_malha"] = "SALOME-OpenFOAM"
    dados["fontes_geometricas"] = {
        "parametros": "geometria/parametros.json",
        "arquitetura_interna": "geometria/arquitetura_e4.json",
        "contrato_fisico_salome": "geometria/salome_tetra/contrato_d93_salome.json",
        "entorno_geometrico_e4": "familias/quarteirao/cenarios/E4/constant/triSurface",
        "perfil": "E4",
        "variante_cobertura": "cumeeira-plana-1m",
        "cumeeira_plana_largura_m": largura_cumeeira,
        "regra_zonas_telhado": "sobreposicao positiva da projecao XY com os retangulos das zonas"
    }
    for casa, piso in (("a", "terreo"), ("b", "terreo"),
                       ("c", "superior")):
        patch = "casa_" + casa.upper() + "_telhado_cumeeira"
        dados["entidades"].append({
            "id": "entidade:" + casa + "/" + piso + "/telhado/cumeeira",
            "tipo": "telhado",
            "papel_termico": "envoltoria_externa",
            "papel_ventilatorio": "nenhum",
            "zonas_conectadas": [],
            "vinculos_malha": [{"grupo_fisico_salome": patch,
                                 "patch_openfoam": patch}]
        })
    zonas_manifesto = set(zona["id"] for zona in dados["zonas"])
    if set(ident for entidade in internas for ident in entidade["zonas_conectadas"]) - zonas_manifesto:
        raise ValueError("arquitetura interna referencia zona fora do manifesto")
    ids_manifesto = set(entidade["id"] for entidade in dados["entidades"])
    for entidade in internas:
        if entidade["id"] in ids_manifesto:
            raise ValueError("id interno duplicado no manifesto: " + entidade["id"])
        dados["entidades"].append(entidade)
        ids_manifesto.add(entidade["id"])
    for nome, tipo, patch in CONTEXTO:
        dados["entidades"].append({
            "id": "entidade:dominio/" + nome,
            "tipo": tipo,
            "papel_termico": "dominio_externo",
            "papel_ventilatorio": "nenhum",
            "zonas_conectadas": [],
            "vinculos_malha": [{"grupo_fisico_salome": patch,
                                 "patch_openfoam": patch}]
        })
    for entidade in dados["entidades"]:
        if entidade["tipo"] != "telhado":
            continue
        partes = entidade["id"][len("entidade:"):].split("/")
        if len(partes) != 4 or partes[2] != "telhado":
            raise ValueError("id de telhado inesperado: " + entidade["id"])
        edificio, piso, _, superficie = partes
        centro = largura / 2.0
        if superficie == "cumeeira":
            retangulo = (centro - meia_cumeeira, 0.0,
                         centro + meia_cumeeira, profundidade)
        elif superficie == "telhado-oeste":
            retangulo = (0.0, 0.0, centro - meia_cumeeira, profundidade)
        elif superficie == "telhado-leste":
            retangulo = (centro + meia_cumeeira, 0.0, largura, profundidade)
        else:
            raise ValueError("superficie de telhado inesperada: " + superficie)
        entidade["zonas_conectadas"] = zonas_sobrepostas(
            zonas_por_piso, "piso:{}/{}".format(edificio, piso), retangulo)
        if not entidade["zonas_conectadas"]:
            raise ValueError("telhado sem zona coberta: " + entidade["id"])
    dados["entidades"].sort(key=lambda item: item["id"])
    return valida.valida(dados)


def main(argv):
    if len(argv) > 2:
        sys.exit("uso: gera_manifesto_canonico.py [saida.json]")
    saida = argv[1] if len(argv) == 2 else SAIDA_PADRAO
    diretorio = os.path.dirname(os.path.abspath(saida))
    if not os.path.isdir(diretorio):
        os.makedirs(diretorio)
    dados = gera()
    with open(saida, "w") as arquivo:
        arquivo.write(texto_canonico(dados))
    patches = sum(len(e.get("vinculos_malha", [])) for e in dados["entidades"])
    print("gerado: " + os.path.relpath(os.path.abspath(saida), RAIZ))
    print("entidades: {} ; patches: {}".format(len(dados["entidades"]), patches))


if __name__ == "__main__":
    main(sys.argv)

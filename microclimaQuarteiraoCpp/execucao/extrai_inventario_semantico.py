#!/usr/bin/env python3
"""Extrai, sem escrita na malha, o inventario semantico de uma polyMesh ASCII."""
from __future__ import print_function

import argparse
import hashlib
import json
import os
import re
import sys

RAIZ = os.path.normpath(os.path.join(os.path.dirname(__file__), "../.."))
sys.path.insert(0, os.path.join(RAIZ, "malha"))
sys.path.insert(0, os.path.dirname(__file__))
import confere_malha
import valida_rede_multizona


def sha256(caminho):
    h = hashlib.sha256()
    with open(caminho, "rb") as arquivo:
        for bloco in iter(lambda: arquivo.read(1024 * 1024), b""):
            h.update(bloco)
    return h.hexdigest()


def canonico(dados):
    return json.dumps(dados, ensure_ascii=True, indent=2, sort_keys=True) + "\n"


def setores(legado):
    nomes = {"0": "sudoeste", "1": "noroeste", "2": "sudeste", "3": "nordeste"}
    achado = re.search(r"_q([0-3])$", legado)
    if not achado:
        raise ValueError("zona D93 sem sufixo legado _q: " + legado)
    return nomes[achado.group(1)]


def id_limpo(texto):
    return texto.replace("_", "-").lower()


def manifesto_d93(caso):
    with open(os.path.join(caso, "caso_quadrantes.json")) as arquivo:
        legado = json.load(arquivo)
    documento = {"versao": valida_rede_multizona.VERSAO,
                 "id": "rede:d93-snappy",
                 "origem_malha": "snappyHexMesh",
                 "camadas": {"entradas": ["edificios", "apartamentos", "pisos", "subdivisoes", "zonas", "entidades"],
                              "grandezas_derivadas": ["inventario_semantico_malha"],
                              "estado": ["temperatura_zona", "pressao_zona"],
                              "resultados": ["balanco_energia_zona", "vazao_aresta"]},
                 "edificios": [], "apartamentos": [], "pisos": [],
                 "subdivisoes": [], "zonas": [], "entidades": []}
    entidades = {}
    zonas_legado = {}
    for casa in legado["casas"]:
        predio = "edificio:" + casa["nome"].lower()
        apartamento = "apartamento:" + casa["nome"].lower() + "/principal"
        documento["edificios"].append({"id": predio})
        documento["apartamentos"].append({"id": apartamento, "edificio_id": predio})
        for zona in casa["zonas"]:
            pavimento = zona["nome"].rsplit("_q", 1)[0]
            piso = "piso:" + casa["nome"].lower() + "/" + id_limpo(pavimento)
            if piso not in [p["id"] for p in documento["pisos"]]:
                documento["pisos"].append({"id": piso, "apartamento_id": apartamento})
            setor = setores(zona["nome"])
            subdivisao = "subdivisao:" + casa["nome"].lower() + "/" + id_limpo(pavimento) + "/" + setor
            if subdivisao not in [s["id"] for s in documento["subdivisoes"]]:
                documento["subdivisoes"].append({"id": subdivisao, "tipo": "setor"})
            ident = "zona:" + casa["nome"].lower() + "/" + id_limpo(pavimento) + "/" + setor
            zonas_legado[(casa["nome"], zona["nome"])] = ident
            documento["zonas"].append({"id": ident, "piso_id": piso,
                                       "subdivisao_id": subdivisao,
                                       "volume_ar_m3": zona["volume_ar_m3"]})
            for componente in zona["componentes"]:
                chave = (casa["nome"], pavimento, componente["tipo"], componente["nome"])
                if chave not in entidades:
                    eid = "entidade:" + casa["nome"].lower() + "/" + id_limpo(pavimento)
                    eid += "/" + id_limpo(componente["tipo"]) + "/" + id_limpo(componente["nome"])
                    entidades[chave] = {"id": eid, "tipo": componente["tipo"],
                                        "papel_termico": "envoltoria_externa",
                                        "papel_ventilatorio": "exterior" if componente["tipo"] == "janela" else "nenhum",
                                        "zonas_conectadas": [], "vinculos_malha": []}
                    if componente.get("patch_cfd"):
                        entidades[chave]["vinculos_malha"].append({"patch_openfoam": componente["patch_cfd"]})
                entidade = entidades[chave]
                if ident not in entidade["zonas_conectadas"]:
                    entidade["zonas_conectadas"].append(ident)
        for ligacao in casa["acoplamentos_interzonais"]:
            a = zonas_legado[(casa["nome"], ligacao["zona_a"])]
            b = zonas_legado[(casa["nome"], ligacao["zona_b"])]
            documento["entidades"].append({
                "id": "interface:" + casa["nome"].lower() + "/" + id_limpo(ligacao["nome"]),
                "tipo": "interface", "papel_termico": "interface_interna",
                "papel_ventilatorio": "nenhum", "zonas_conectadas": [a, b],
                "vinculos_malha": []})
    documento["entidades"].extend(entidades.values())
    documento["edificios"].sort(key=lambda x: x["id"])
    documento["apartamentos"].sort(key=lambda x: x["id"])
    documento["pisos"].sort(key=lambda x: x["id"])
    documento["subdivisoes"].sort(key=lambda x: x["id"])
    documento["zonas"].sort(key=lambda x: x["id"])
    documento["entidades"].sort(key=lambda x: x["id"])
    return valida_rede_multizona.valida(documento)


def extrai(documento, poly_mesh):
    valida_rede_multizona.valida(documento)
    pontos = confere_malha.le_pontos(poly_mesh)
    faces = confere_malha.le_todas_as_faces(poly_mesh)
    patches = {}
    for nome, inicio, quantidade in confere_malha.le_boundary(poly_mesh):
        area = 0.0
        for face in faces[inicio:inicio + quantidade]:
            area += confere_malha.area_e_momento(pontos, face)[0]
        patches[nome] = {"numero_faces": quantidade, "area_m2": area}
    saida = []
    for entidade in sorted(documento["entidades"], key=lambda x: x["id"]):
        vinculos = []
        for vinculo in entidade.get("vinculos_malha", []):
            patch = vinculo["patch_openfoam"]
            if patch not in patches:
                raise ValueError("patch ausente na malha: " + patch)
            dado = {"patch_openfoam": patch, "numero_faces": patches[patch]["numero_faces"],
                    "area_m2": patches[patch]["area_m2"]}
            if "grupo_fisico_salome" in vinculo:
                dado["grupo_fisico_salome"] = vinculo["grupo_fisico_salome"]
            vinculos.append(dado)
        saida.append({"id": entidade["id"], "tipo": entidade["tipo"],
                      "papel_termico": entidade["papel_termico"],
                      "papel_ventilatorio": entidade["papel_ventilatorio"],
                      "zonas_conectadas": sorted(entidade["zonas_conectadas"]),
                      "vinculos_malha": sorted(vinculos, key=lambda x: x["patch_openfoam"])})
    hashes = {}
    for nome in ("points", "faces", "boundary"):
        hashes[nome] = sha256(os.path.join(poly_mesh, nome))
    return {"versao": "inventario-semantico-0.1", "contrato_id": documento["id"],
            "origem_malha": documento["origem_malha"], "hashes_polyMesh": hashes,
            "entidades": saida}


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    grupo = parser.add_mutually_exclusive_group(required=True)
    grupo.add_argument("--contrato")
    grupo.add_argument("--d93-caso")
    parser.add_argument("--poly-mesh")
    parser.add_argument("saida")
    args = parser.parse_args(argv[1:])
    if args.d93_caso:
        documento = manifesto_d93(args.d93_caso)
        poly_mesh = os.path.join(args.d93_caso, "constant", "polyMesh")
    else:
        documento = valida_rede_multizona.carrega(args.contrato)
        if not args.poly_mesh:
            parser.error("--poly-mesh e obrigatorio com --contrato")
        poly_mesh = args.poly_mesh
    with open(args.saida, "w") as arquivo:
        arquivo.write(canonico(extrai(documento, poly_mesh)))


if __name__ == "__main__":
    main(sys.argv)

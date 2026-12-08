#!/usr/bin/env python3
"""Valida o contrato semantico da Fase 0 (Python 3.6, somente stdlib)."""
from __future__ import print_function

import json
import sys

VERSAO = "rede-multizona-0.1"
ORIGENS = set(["snappyHexMesh", "SALOME-OpenFOAM", "sem_malha"])
TIPOS_ENTIDADE = set(["parede", "laje", "laje_cobertura", "janela", "porta",
                      "escada", "piso", "telhado", "interface", "terreno",
                      "rua", "calcada", "garagem", "fronteira_dominio"])
PAPEIS_TERMICOS = set(["envoltoria_externa", "interface_interna", "dominio_externo"])
PAPEIS_VENTILATORIOS = set(["nenhum", "exterior", "interzonal", "vertical"])


def invalido(mensagem):
    raise ValueError("contrato multizona: " + mensagem)


def exige_id(objeto, onde):
    if not isinstance(objeto, dict) or not isinstance(objeto.get("id"), str) or not objeto["id"]:
        invalido(onde + " sem id estavel")
    return objeto["id"]


def lista(documento, chave):
    valor = documento.get(chave, [])
    if not isinstance(valor, list):
        invalido(chave + " deve ser lista")
    return valor


def valida(documento):
    if not isinstance(documento, dict):
        invalido("raiz deve ser objeto")
    if documento.get("versao") != VERSAO:
        invalido("versao deve ser " + VERSAO)
    exige_id(documento, "raiz")
    if documento.get("origem_malha") not in ORIGENS:
        invalido("origem_malha invalida")
    camadas = documento.get("camadas")
    if not isinstance(camadas, dict):
        invalido("camadas deve ser objeto")
    chaves_camadas = set(["entradas", "grandezas_derivadas", "estado", "resultados"])
    if set(camadas) != chaves_camadas:
        invalido("camadas deve separar entradas, derivadas, estado e resultados")
    for chave in chaves_camadas:
        if not isinstance(camadas[chave], list) or not all(isinstance(x, str) and x for x in camadas[chave]):
            invalido("camada invalida: " + chave)

    vistos = set([documento["id"]])
    por_tipo = {}
    for chave in ("edificios", "apartamentos", "pisos", "subdivisoes", "zonas", "entidades"):
        itens = lista(documento, chave)
        ids = set()
        for posicao, item in enumerate(itens):
            ident = exige_id(item, chave + "[" + str(posicao) + "]")
            if ident in vistos:
                invalido("id duplicado: " + ident)
            vistos.add(ident)
            ids.add(ident)
        por_tipo[chave] = ids

    if not por_tipo["zonas"]:
        invalido("sem zonas")
    for item in lista(documento, "apartamentos"):
        if item.get("edificio_id") not in por_tipo["edificios"]:
            invalido("apartamento com edificio inexistente: " + item["id"])
    for item in lista(documento, "pisos"):
        if item.get("apartamento_id") not in por_tipo["apartamentos"]:
            invalido("piso com apartamento inexistente: " + item["id"])
    for item in lista(documento, "zonas"):
        if item.get("piso_id") not in por_tipo["pisos"]:
            invalido("zona com piso inexistente: " + item["id"])
        volume = item.get("volume_ar_m3")
        if not isinstance(volume, (int, float)) or volume <= 0:
            invalido("zona com volume nao positivo: " + item["id"])
        subdivisao = item.get("subdivisao_id")
        if subdivisao is not None and subdivisao not in por_tipo["subdivisoes"]:
            invalido("zona com subdivisao inexistente: " + item["id"])

    patches = set()
    for item in lista(documento, "entidades"):
        zonas = item.get("zonas_conectadas")
        if not isinstance(zonas, list):
            invalido("zonas_conectadas invalida: " + item["id"])
        if len(zonas) != len(set(zonas)):
            invalido("zonas repetidas na entidade: " + item["id"])
        for zona in zonas:
            if zona not in por_tipo["zonas"]:
                invalido("entidade com zona inexistente: " + item["id"])
        for chave in ("tipo", "papel_termico", "papel_ventilatorio"):
            if not isinstance(item.get(chave), str) or not item[chave]:
                invalido("entidade sem " + chave + ": " + item["id"])
        if item["tipo"] not in TIPOS_ENTIDADE:
            invalido("tipo de entidade invalido: " + item["id"])
        if item["papel_termico"] not in PAPEIS_TERMICOS:
            invalido("papel termico invalido: " + item["id"])
        if item["papel_ventilatorio"] not in PAPEIS_VENTILATORIOS:
            invalido("papel ventilatorio invalido: " + item["id"])
        contexto = item["papel_termico"] == "dominio_externo"
        if contexto:
            if zonas:
                invalido("entidade de dominio nao liga zonas: " + item["id"])
            if item["papel_ventilatorio"] != "nenhum":
                invalido("entidade de dominio sem papel ventilatorio: " + item["id"])
        elif not zonas:
            invalido("entidade sem zonas conectadas: " + item["id"])
        if item["papel_ventilatorio"] in ("interzonal", "vertical") and len(zonas) != 2:
            invalido("interface ventilatoria deve ligar duas zonas: " + item["id"])
        vinculos = item.get("vinculos_malha", [])
        if not isinstance(vinculos, list):
            invalido("vinculos_malha deve ser lista: " + item["id"])
        for vinculo in vinculos:
            if not isinstance(vinculo, dict):
                invalido("vinculo invalido: " + item["id"])
            patch = vinculo.get("patch_openfoam")
            if not isinstance(patch, str) or not patch:
                invalido("vinculo sem patch_openfoam: " + item["id"])
            if patch in patches:
                invalido("patch ligado a mais de uma entidade: " + patch)
            patches.add(patch)
            grupo = vinculo.get("grupo_fisico_salome")
            if grupo is not None and (not isinstance(grupo, str) or not grupo):
                invalido("grupo_fisico_salome invalido: " + item["id"])
    return documento


def grafo(documento):
    """Extrai apenas a topologia ventilatoria; nao calcula vazao nem area."""
    valida(documento)
    nos = [{"id": "no:exterior", "papel": "exterior"}]
    for zona in documento["zonas"]:
        nos.append({"id": "no:" + zona["id"], "papel": "zona"})
    arestas = []
    for entidade in documento["entidades"]:
        papel = entidade["papel_ventilatorio"]
        zonas = entidade["zonas_conectadas"]
        if papel == "nenhum":
            continue
        if papel == "exterior":
            for zona in zonas:
                arestas.append({
                    "id": "aresta:" + entidade["id"] + "/" + zona,
                    "tipo": entidade["tipo"],
                    "no_a": "no:" + zona,
                    "no_b": "no:exterior"
                })
        else:
            arestas.append({
                "id": "aresta:" + entidade["id"],
                "tipo": entidade["tipo"],
                "no_a": "no:" + zonas[0],
                "no_b": "no:" + zonas[1]
            })
    nos.sort(key=lambda item: item["id"])
    arestas.sort(key=lambda item: item["id"])
    return {"versao": VERSAO, "contrato_id": documento["id"],
            "nos": nos, "arestas": arestas}


def serializa_grafo(documento):
    return json.dumps(grafo(documento), sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True) + "\n"


def carrega(caminho):
    with open(caminho) as arquivo:
        return valida(json.load(arquivo))


def main(argv):
    if len(argv) != 2:
        sys.exit("uso: valida_rede_multizona.py CONTRATO.json")
    carrega(argv[1])
    print("ok")


if __name__ == "__main__":
    main(sys.argv)

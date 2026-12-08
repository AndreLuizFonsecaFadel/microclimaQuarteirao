#!/usr/bin/env python3
"""Valida e compara inventarios semanticos de malhas, sem ler a malha."""
from __future__ import print_function

import json
import sys

VERSAO = "inventario-semantico-0.1"
ORIGENS = set(["snappyHexMesh", "SALOME-OpenFOAM"])


def invalido(mensagem):
    raise ValueError("inventario semantico: " + mensagem)


def texto(valor, onde):
    if not isinstance(valor, str) or not valor:
        invalido(onde + " deve ser texto nao vazio")


def valida(dados):
    """Valida a forma derivada; IDs, e nao patches, definem equivalencia."""
    if not isinstance(dados, dict) or dados.get("versao") != VERSAO:
        invalido("versao invalida")
    texto(dados.get("contrato_id"), "contrato_id")
    origem = dados.get("origem_malha")
    if origem not in ORIGENS:
        invalido("origem_malha invalida")
    hashes = dados.get("hashes_polyMesh")
    if not isinstance(hashes, dict) or set(hashes) != set(["points", "faces", "boundary"]):
        invalido("hashes_polyMesh incompletos")
    for chave in sorted(hashes):
        texto(hashes[chave], "hash de " + chave)
    entidades = dados.get("entidades")
    if not isinstance(entidades, list):
        invalido("entidades deve ser lista")
    ids = set()
    patches = set()
    for entidade in entidades:
        if not isinstance(entidade, dict):
            invalido("entidade invalida")
        ident = entidade.get("id")
        texto(ident, "id de entidade")
        if ident in ids:
            invalido("id de entidade duplicado: " + ident)
        ids.add(ident)
        for chave in ("tipo", "papel_termico", "papel_ventilatorio"):
            texto(entidade.get(chave), chave + " de " + ident)
        zonas = entidade.get("zonas_conectadas")
        if not isinstance(zonas, list) or len(zonas) != len(set(zonas)):
            invalido("zonas_conectadas invalida: " + ident)
        if entidade.get("papel_termico") != "dominio_externo" and not zonas:
            invalido("entidade termica sem zona: " + ident)
        for zona in zonas:
            texto(zona, "zona de " + ident)
        vinculos = entidade.get("vinculos_malha")
        if not isinstance(vinculos, list):
            invalido("vinculos_malha invalido: " + ident)
        for vinculo in vinculos:
            if not isinstance(vinculo, dict):
                invalido("vinculo invalido: " + ident)
            patch = vinculo.get("patch_openfoam")
            texto(patch, "patch de " + ident)
            if patch in patches:
                invalido("patch ligado a mais de uma entidade: " + patch)
            patches.add(patch)
            area = vinculo.get("area_m2")
            if not isinstance(area, (int, float)) or area < 0:
                invalido("area invalida: " + ident)
            faces = vinculo.get("numero_faces")
            if not isinstance(faces, int) or faces < 0:
                invalido("numero_faces invalido: " + ident)
            grupo = vinculo.get("grupo_fisico_salome")
            if origem == "SALOME-OpenFOAM":
                texto(grupo, "grupo_fisico_salome de " + ident)
            elif grupo is not None:
                texto(grupo, "grupo_fisico_salome de " + ident)
    return dados


def por_id(dados):
    return dict((entidade["id"], entidade) for entidade in dados["entidades"])


def resumo_vinculos(entidade):
    resultado = []
    for vinculo in entidade["vinculos_malha"]:
        resultado.append({
            "grupo_fisico_salome": vinculo.get("grupo_fisico_salome"),
            "patch_openfoam": vinculo["patch_openfoam"],
            "area_m2": vinculo["area_m2"],
            "numero_faces": vinculo["numero_faces"]
        })
    return sorted(resultado, key=lambda item: item["patch_openfoam"])


def resumo_patches(entidade):
    """Identidade portavel: origem da malha nao participa desta comparacao."""
    return sorted(vinculo["patch_openfoam"]
                  for vinculo in entidade["vinculos_malha"])


def resumo_proveniencia(entidade):
    """Rastreabilidade adicional, por exemplo o grupo CAD SALOME."""
    resultado = [{"patch_openfoam": vinculo["patch_openfoam"],
                  "grupo_fisico_salome": vinculo.get("grupo_fisico_salome")}
                 for vinculo in entidade["vinculos_malha"]]
    return sorted(resultado, key=lambda item: item["patch_openfoam"])


def area_total(entidade):
    return sum(vinculo["area_m2"] for vinculo in entidade["vinculos_malha"])


def compara(a, b):
    """Compara semantica por ID; patch/area sao evidencia, nunca chave."""
    valida(a)
    valida(b)
    mapa_a = por_id(a)
    mapa_b = por_id(b)
    comuns = sorted(set(mapa_a) & set(mapa_b))
    divergencias = []
    mapeamentos = []
    for ident in comuns:
        esquerda = mapa_a[ident]
        direita = mapa_b[ident]
        campos = []
        for chave in ("tipo", "papel_termico", "papel_ventilatorio"):
            if esquerda[chave] != direita[chave]:
                campos.append(chave)
        if sorted(esquerda["zonas_conectadas"]) != sorted(direita["zonas_conectadas"]):
            campos.append("zonas_conectadas")
        area_a = area_total(esquerda)
        area_b = area_total(direita)
        if area_a != area_b:
            campos.append("area_m2")
        vinculos_a = resumo_vinculos(esquerda)
        vinculos_b = resumo_vinculos(direita)
        patches_a = resumo_patches(esquerda)
        patches_b = resumo_patches(direita)
        if patches_a != patches_b:
            campos.append("patches_openfoam")
        if campos:
            divergencias.append({"id": ident, "campos": campos,
                                 "area_a_m2": area_a, "area_b_m2": area_b,
                                 "diferenca_area_m2": area_b - area_a,
                                 "vinculos_a": vinculos_a,
                                 "vinculos_b": vinculos_b})
        mapeamentos.append({"id": ident, "patches_a": patches_a,
                             "patches_b": patches_b,
                             "proveniencia_a": resumo_proveniencia(esquerda),
                             "proveniencia_b": resumo_proveniencia(direita),
                             "medidas_a": vinculos_a, "medidas_b": vinculos_b})
    faltam_a = sorted(set(mapa_a) - set(mapa_b))
    faltam_b = sorted(set(mapa_b) - set(mapa_a))
    # Patches e grupos CAD sao evidencias de rastreabilidade, nao identidade.
    # A estrutura portavel e formada pelo ID e pelos campos semanticos acima.
    estrutural = not faltam_a and not faltam_b and not any(
        set(item["campos"]) - set(["area_m2", "patches_openfoam"])
        for item in divergencias)
    return {"versao": "comparacao-inventario-0.1",
            "origem_a": a["origem_malha"], "origem_b": b["origem_malha"],
            "entidades_correspondentes": comuns,
            "somente_a": faltam_a, "somente_b": faltam_b,
            "divergencias": divergencias, "mapeamentos_patch": mapeamentos,
            "estrutura_equivalente": estrutural}


def carrega(caminho):
    with open(caminho) as arquivo:
        return valida(json.load(arquivo))


def main(argv):
    if len(argv) not in (3, 4):
        sys.exit("uso: compara_inventarios_semanticos.py A.json B.json [SAIDA.json]")
    resultado = compara(carrega(argv[1]), carrega(argv[2]))
    texto_saida = json.dumps(resultado, indent=2, sort_keys=True) + "\n"
    if len(argv) == 4:
        with open(argv[3], "w") as arquivo:
            arquivo.write(texto_saida)
    else:
        print(texto_saida, end="")


if __name__ == "__main__":
    main(sys.argv)

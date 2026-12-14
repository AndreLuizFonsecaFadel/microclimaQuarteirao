#!/usr/bin/env python3
"""Acrescenta a um caso_quadrantes.json a casa ``solo``: uma zona-reservatorio
(D101: zona:solo/<patch>/unico) por patch de chao da malha.

Cada zona tem ar imposto na temperatura do solo profundo e um componente com a
camada efetiva do material (termica/materiais.json). O CFD fornece a face
externa do componente; a face interna troca com o reservatorio. As areas saem
da malha do caso (constant/polyMesh), nunca de outro relatorio.

Hipoteses (PENDENTE-d101-modelo-termico-solo): propriedades dos materiais e
temperatura do solo profundo sao de conhecimento geral, nao medidas.

Uso: adiciona_solo.py <caso> PATCH=MATERIAL [PATCH=MATERIAL ...]
         [--temperatura-profunda K]
"""
import argparse
import json
import os
import sys

RAIZ = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(RAIZ, "termica"))
sys.path.insert(0, os.path.join(RAIZ, "malha"))
import composicao_termica
import confere_malha

TEMPERATURA_PROFUNDA_PADRAO_K = 293.15


def areas_dos_patches(caso, patches):
    pm = os.path.join(caso, "constant", "polyMesh")
    pontos = confere_malha.le_pontos(pm)
    faces = confere_malha.le_todas_as_faces(pm)
    fronteira = {n: (s, k) for n, s, k in confere_malha.le_boundary(pm)}
    saida = {}
    for patch in patches:
        if patch not in fronteira:
            raise ValueError("patch ausente na malha: " + patch)
        inicio, n = fronteira[patch]
        if n == 0:
            raise ValueError("patch sem faces: " + patch)
        saida[patch] = sum(confere_malha.area_e_momento(pontos, f)[0]
                           for f in faces[inicio:inicio + n])
    return saida


def acrescenta(contrato, solo, catalogo=None):
    """Devolve uma copia de ``contrato`` (caso_quadrantes) com a casa solo."""
    if any(c["nome"] == composicao_termica.EDIFICIO_SOLO for c in contrato["casas"]):
        raise ValueError("o contrato ja tem a casa solo")
    novo = composicao_termica.contrato_do_solo(
        solo, contrato["temperatura_ceu_K"], catalogo)
    for patch in novo["pesos_declarados"]:
        if patch in contrato.get("pesos_declarados", {}):
            raise ValueError("patch de solo ja declarado no contrato: " + patch)
    saida = json.loads(json.dumps(contrato))
    saida["casas"].extend(novo["casas"])
    saida.setdefault("pesos_declarados", {}).update(novo["pesos_declarados"])
    return saida


def main():
    analisador = argparse.ArgumentParser(description=__doc__)
    analisador.add_argument("caso")
    analisador.add_argument("patch_material", nargs="+", metavar="PATCH=MATERIAL")
    analisador.add_argument("--temperatura-profunda", type=float,
                            default=TEMPERATURA_PROFUNDA_PADRAO_K)
    args = analisador.parse_args()
    caso = os.path.abspath(args.caso)
    pares = [item.split("=", 1) for item in args.patch_material]
    if any(len(p) != 2 or not all(p) for p in pares):
        sys.exit("use PATCH=MATERIAL")
    areas = areas_dos_patches(caso, [p for p, _ in pares])
    solo = {"temperatura_profunda_K": args.temperatura_profunda,
            "patches": [{"patch": p, "material": m, "area_m2": areas[p]}
                        for p, m in pares]}
    caminho = os.path.join(caso, "caso_quadrantes.json")
    with open(caminho) as arquivo:
        contrato = json.load(arquivo)
    novo = acrescenta(contrato, solo)
    with open(caminho, "w") as arquivo:
        json.dump(novo, arquivo, indent=2, sort_keys=True)
        arquivo.write("\n")
    print(json.dumps({p: round(a, 3) for p, a in areas.items()}, sort_keys=True))
    print("casa solo acrescentada em " + caminho)


if __name__ == "__main__":
    main()

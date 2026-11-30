#!/usr/bin/env python3
"""Verifica conservacao de areas e conectividade na malha de um caso real."""
import json
import os
import sys

RAIZ = os.path.normpath(os.path.join(os.path.dirname(__file__), "../.."))
sys.path.insert(0, os.path.join(RAIZ, "termica"))
sys.path.insert(0, os.path.join(RAIZ, "malha"))
import confere_malha
import gera_quadrantes
import modelo_zona
import multizona_quadrantes


def main(caso):
    with open(os.path.join(caso, "caso_janelas.json")) as f:
        original = json.load(f)
    dados = gera_quadrantes.gera(caso)
    casas_originais = {c["nome"]: c for c in original["casas"]}
    pm = os.path.join(caso, "constant", "polyMesh")
    pontos = confere_malha.le_pontos(pm)
    faces = confere_malha.le_todas_as_faces(pm)
    areas = {}
    for nome, inicio, qtd in confere_malha.le_boundary(pm):
        if nome.startswith("casa_") and qtd:
            areas[nome] = sum(confere_malha.area_e_momento(pontos, f)[0]
                              for f in faces[inicio:inicio + qtd])
    recebidas = {}
    resultados = []
    for casa in dados["casas"]:
        original_casa = casas_originais[casa["nome"]]
        esperado = 8 if casa["nome"] == "C" else 4
        if len(casa["zonas"]) != esperado:
            raise AssertionError("numero incorreto de zonas")
        if abs(sum(z["volume_ar_m3"] for z in casa["zonas"]) -
               original_casa["volume_ar_m3"]) > 1e-8:
            raise AssertionError("volume nao conservado")
        if len(casa["acoplamentos_interzonais"]) != (12 if esperado == 8 else 4):
            raise AssertionError("numero de interfaces incorreto")
        for zona in casa["zonas"]:
            for c in zona["componentes"]:
                if "patch_cfd" in c:
                    recebidas[c["patch_cfd"]] = (
                        recebidas.get(c["patch_cfd"], 0) + c["area_m2"])
        resultado = multizona_quadrantes.resolve(casa)
        if any(abs(z["temperatura_ar_interno_K"] - 293.15) > 1e-6
               for z in resultado["zonas"]):
            raise AssertionError("estado inicial nao isotermico")
        resultados.append(resultado)
    if set(areas) != set(recebidas):
        raise AssertionError("patches de superficie divergentes")
    for patch in areas:
        if abs(areas[patch] - recebidas[patch]) > 1e-7:
            raise AssertionError("area nao conservada: " + patch)
    estado = modelo_zona.extrai_estado_temico({"casas": resultados})
    for casa in dados["casas"]:
        multizona_quadrantes.resolve(
            casa, estado_anterior=estado["casas"][casa["nome"]], delta_t_s=0.2)
    print("OK: 20 zonas, areas, volumes, interfaces e passo isotermico")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("uso: testa_gera_quadrantes.py CASO")
    main(sys.argv[1])

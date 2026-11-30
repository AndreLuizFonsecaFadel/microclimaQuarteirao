#!/usr/bin/env python3
"""Compara passos temporais de zonas com forçantes sinteticas, sem CFD."""
import copy
import json
import os
import sys

ROOT = os.path.normpath(os.path.join(os.path.dirname(__file__), "../.."))
sys.path.insert(0, os.path.join(ROOT, "termica"))
import gera_caso_permanente
import modelo_zona
import compara_transiente


def main():
    caso = gera_caso_permanente.calcula()
    inicial = modelo_zona.extrai_estado_temico(modelo_zona.calcula_dados(caso))
    quente = copy.deepcopy(caso)
    for casa in quente["casas"]:
        componentes = (casa.get("componentes") or
                       [c for zona in casa["zonas"] for c in zona["componentes"]])
        for componente in componentes:
            componente["temperatura_externa_K"] = 313.15
    estados = {}
    for passo in (600, 300, 150):
        estado = copy.deepcopy(inicial)
        for tempo in range(passo, 3601, passo):
            resultado = modelo_zona.calcula_dados_transiente(
                quente, estado, float(passo), float(tempo))
            for casa in resultado["casas"]:
                if not casa["convergiu"]:
                    raise ValueError("solver de zona nao convergiu: " + casa["nome"])
            estado = modelo_zona.extrai_estado_temico(resultado)
        estados[passo] = compara_transiente.folhas(estado)
    saida = {"tempo_final_s": 3600, "passos_s": [600, 300, 150],
             "temperatura_externa_K": 313.15}
    for a, b in ((600, 300), (300, 150)):
        chaves = sorted(estados[a])
        if chaves != sorted(estados[b]):
            raise ValueError("estados de zonas incompativeis")
        zonas = [k for k in chaves if k.endswith("/temperatura_ar_interno_K")]
        saida["{}_{}_todas_temperaturas_K".format(a, b)] = (
            compara_transiente.metricas([estados[a][k] for k in chaves],
                                       [estados[b][k] for k in chaves]))
        saida["{}_{}_temperaturas_ar_K".format(a, b)] = (
            compara_transiente.metricas([estados[a][k] for k in zonas],
                                       [estados[b][k] for k in zonas]))
    print(json.dumps(saida, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()

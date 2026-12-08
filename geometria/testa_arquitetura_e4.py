#!/usr/bin/env python3
"""Teste estrutural da fonte parametrica interna E4, sem CAD ou CFD."""
from __future__ import print_function

import copy
import json
import os
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, AQUI)
import valida_arquitetura_e4 as arquitetura


def exige(condicao, mensagem):
    if not condicao:
        raise AssertionError(mensagem)


def substitui(objeto, antigo, novo):
    if isinstance(objeto, dict):
        return dict((chave, substitui(valor, antigo, novo))
                    for chave, valor in objeto.items())
    if isinstance(objeto, list):
        return [substitui(valor, antigo, novo) for valor in objeto]
    if isinstance(objeto, str):
        return objeto.replace(antigo, novo)
    return objeto


def main():
    dados, entidades = arquitetura.carrega()
    exige(dados["limites"]["altera_envelope_externo"] is False,
          "arquitetura interna nao pode alterar envelope")
    exige(set(item["id"] for item in dados["edificios"]) ==
          set(["edificio:a", "edificio:b", "edificio:c", "edificio:d"]),
          "configuracao deve declarar as quatro casas")
    exige(len(entidades) == 45, "quantidade de entidades internas")
    tipos = dict((tipo, sum(1 for item in entidades if item["tipo"] == tipo))
                 for tipo in ("parede", "porta", "laje", "escada"))
    exige(tipos == {"parede": 20, "porta": 20, "laje": 4, "escada": 1},
          "cobertura dos elementos internos")
    exige(all(not item["vinculos_malha"] for item in entidades),
          "elemento interno nao pode ganhar patch CFD antes da malha")
    exige(all(item["papel_ventilatorio"] == "nenhum" for item in entidades),
          "Fase 0 nao pode iniciar lei de vazao")
    escadas = [item for item in entidades if item["tipo"] == "escada"]
    exige(escadas[0]["zonas_conectadas"] == ["zona:c/terreo/sudoeste",
                                               "zona:c/superior/sudoeste"],
          "escada deve ligar pisos correspondentes")

    prova = copy.deepcopy(dados)
    casa_x = substitui(copy.deepcopy(dados["edificios"][0]), ":a", ":x")
    casa_x = substitui(casa_x, "casa:A", "casa:X")
    prova["edificios"].append(casa_x)
    parametros = arquitetura.le_json(arquitetura.PARAMETROS)["parametros"]
    exige(len(arquitetura.valida(prova, parametros)) == 53,
          "nucleo deve aceitar uma casa terrea adicional sem regra especial")

    caminho_manifesto = os.path.join(AQUI, "manifestos", "E4_salome_cumeeira1m.json")
    with open(caminho_manifesto) as arquivo:
        manifesto = json.load(arquivo)
    internas = [item for item in manifesto["entidades"]
                if item["id"] in set(entidade["id"] for entidade in entidades)]
    exige(len(internas) == 45, "manifesto deve carregar arquitetura interna")
    exige(sum(len(item.get("vinculos_malha", [])) for item in manifesto["entidades"]) == 62,
          "arquitetura interna nao muda cobertura da malha externa")
    externas = [item for item in manifesto["entidades"]
                if item["id"].startswith("entidade:dominio/")]
    exige(len(externas) == 12, "manifesto deve conter as doze entidades externas")
    exige(set(item["tipo"] for item in externas) ==
          set(["fronteira_dominio", "terreno", "garagem", "calcada", "rua"]),
          "manifesto deve conter todas as categorias externas")
    exige(all(item["papel_termico"] == "dominio_externo" for item in externas),
          "entorno nao participa do contrato termico interno")
    exige(all(len(item["vinculos_malha"]) == 1 for item in externas),
          "cada entidade externa deve ter grupo fisico e patch")

    mutado = copy.deepcopy(dados)
    casa_c_mutada = next(item for item in mutado["edificios"] if item["id"] == "edificio:c")
    casa_c_mutada["apartamentos"][0]["pisos"][1]["zonas"][0]["retangulo_local_m"] = [0.0, 0.0, 5.0, 6.0]
    try:
        arquitetura.valida(mutado, parametros)
    except ValueError:
        pass
    else:
        raise AssertionError("sobreposicao de zona aceita")

    mutado = copy.deepcopy(dados)
    casa_c_mutada = next(item for item in mutado["edificios"] if item["id"] == "edificio:c")
    del casa_c_mutada["apartamentos"][0]["pisos"][0]["portas_internas"][3]
    try:
        arquitetura.valida(mutado, parametros)
    except ValueError:
        pass
    else:
        raise AssertionError("parede sem porta aceita")
    print("ok")


if __name__ == "__main__":
    main()

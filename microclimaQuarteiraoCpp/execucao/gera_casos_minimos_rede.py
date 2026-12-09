#!/usr/bin/env python3
"""Gera os seis contratos minimos versionados da Fase 0 (Python 3.6)."""
from __future__ import print_function

import json
import os
import sys

VERSAO = "rede-multizona-0.1"
RAIZ = os.path.normpath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(RAIZ, "..", "geometria"))
import identificadores_e4 as d101
DESTINO = os.path.join(RAIZ, "contratos", "casos")


def entidade(ident, tipo, termico, ventilatorio, zonas):
    return {"id": ident, "tipo": tipo, "papel_termico": termico,
            "papel_ventilatorio": ventilatorio, "zonas_conectadas": zonas,
            "vinculos_malha": []}


def documento(nome, apartamentos, pisos_por_apartamento, zonas_por_piso):
    resultado = {"versao": VERSAO, "id": "rede:" + nome,
                 "origem_malha": "sem_malha", "edificios": [{"id": "edificio:teste"}],
                 "camadas": {"entradas": ["edificios", "apartamentos", "pisos", "subdivisoes", "zonas", "entidades"],
                              "grandezas_derivadas": ["inventario_semantico_malha"],
                              "estado": ["temperatura_zona", "pressao_zona"],
                              "resultados": ["balanco_energia_zona", "vazao_aresta"]},
                 "apartamentos": [], "pisos": [], "subdivisoes": [],
                 "zonas": [], "entidades": []}
    zonas_por_chave = {}
    varias = len(apartamentos) > 1

    def piso_token(apartamento, piso):
        # Um piso e unico no edificio; com varias unidades o token as distingue.
        return "{}-{}".format(apartamento, piso) if varias else piso

    for apartamento in apartamentos:
        apt_id = d101.apartamento_id("teste", apartamento)
        resultado["apartamentos"].append({"id": apt_id, "edificio_id": "edificio:teste"})
        for piso in pisos_por_apartamento[apartamento]:
            token = piso_token(apartamento, piso)
            piso_id = d101.piso_id("teste", token)
            resultado["pisos"].append({"id": piso_id, "apartamento_id": apt_id})
            chaves = []
            for zona in zonas_por_piso[apartamento][piso]:
                zona_id = d101.zona_id("teste", token, zona)
                resultado["zonas"].append({"id": zona_id, "piso_id": piso_id,
                                            "apartamento_id": apt_id,
                                            "volume_ar_m3": 30.0})
                resultado["entidades"].append(entidade(
                    d101.entidade_id("teste", token, "parede", "externa-" + zona),
                    "parede", "envoltoria_externa", "nenhum", [zona_id]))
                resultado["entidades"].append(entidade(
                    d101.entidade_id("teste", token, "janela", "externa-" + zona),
                    "janela", "envoltoria_externa", "exterior", [zona_id]))
                chaves.append(zona_id)
            zonas_por_chave[(apartamento, piso)] = chaves
            for indice in range(1, len(chaves)):
                resultado["entidades"].append(entidade(
                    d101.entidade_id("teste", token, "porta", "porta-" + str(indice)),
                    "porta", "interface_interna", "interzonal", [chaves[indice - 1], chaves[indice]]))
    for apartamento in apartamentos:
        pisos = pisos_por_apartamento[apartamento]
        for indice in range(1, len(pisos)):
            inferior = zonas_por_chave[(apartamento, pisos[indice - 1])][0]
            superior = zonas_por_chave[(apartamento, pisos[indice])][0]
            base = piso_token(apartamento, pisos[indice - 1])
            destino = "para-" + piso_token(apartamento, pisos[indice])
            resultado["entidades"].append(entidade(
                d101.entidade_id("teste", base, "laje", destino), "laje",
                "interface_interna", "nenhum", [inferior, superior]))
            resultado["entidades"].append(entidade(
                d101.entidade_id("teste", base, "escada", destino), "escada",
                "interface_interna", "vertical", [inferior, superior]))
    return resultado


def grava(nome, apartamentos, pisos, zonas):
    caminho = os.path.join(DESTINO, nome + ".json")
    with open(caminho, "w") as arquivo:
        json.dump(documento(nome, apartamentos, pisos, zonas), arquivo,
                  sort_keys=True, indent=2, separators=(",", ": "))
        arquivo.write("\n")


def main():
    if not os.path.isdir(DESTINO):
        os.makedirs(DESTINO)
    grava("uma_zona", ["principal"], {"principal": ["terreo"]},
          {"principal": {"terreo": ["sala"]}})
    grava("duas_zonas", ["principal"], {"principal": ["terreo"]},
          {"principal": {"terreo": ["sala", "cozinha"]}})
    grava("quatro_quadrantes", ["principal"], {"principal": ["terreo"]},
          {"principal": {"terreo": ["sudoeste", "noroeste", "sudeste", "nordeste"]}})
    grava("dois_pisos", ["principal"], {"principal": ["terreo", "superior"]},
          {"principal": {"terreo": ["sala"], "superior": ["quarto"]}})
    grava("dois_apartamentos", ["esquerdo", "direito"],
          {"esquerdo": ["terreo"], "direito": ["terreo"]},
          {"esquerdo": {"terreo": ["sala"]}, "direito": {"terreo": ["sala"]}})
    cinco = ["sala", "cozinha", "quarto-1", "quarto-2", "banheiro"]
    grava("vinte_zonas", ["bloco-a", "bloco-b"],
          {"bloco-a": ["terreo", "superior"], "bloco-b": ["terreo", "superior"]},
          {"bloco-a": {"terreo": cinco, "superior": cinco},
           "bloco-b": {"terreo": cinco, "superior": cinco}})


if __name__ == "__main__":
    main()

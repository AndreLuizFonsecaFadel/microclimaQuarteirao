#!/usr/bin/env python3
"""Catalogo e selecao opt-in de portas e janelas do E4.

O catalogo usa IDs semanticos, nao nomes de patch. Toda abertura nasce
fechada; um cenario apenas declara as excecoes abertas. A transmissao solar da
janela e um controle distinto: ``fracao_solar_transmitida`` multiplica a
transmitancia do vidro, inclusive se a abertura de ar estiver fechada.
"""
from __future__ import print_function

import json
import math
import os
import sys

RAIZ = os.path.normpath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(RAIZ, "geometria"))
import gera_janelas_piloto as janelas


def _arquitetura():
    with open(os.path.join(RAIZ, "geometria", "arquitetura_e4.json")) as arq:
        return json.load(arq)


def catalogo_e4():
    """Devolve portas e janelas individuais, todas fechadas por padrao."""
    cfg = janelas.configura()
    resultado = {}
    for edificio in _arquitetura()["edificios"]:
        codigo = edificio["id"].split(":", 1)[1]
        apartamento = edificio["apartamentos"][0]
        for piso in apartamento["pisos"]:
            nivel = piso["id"].rsplit("/", 1)[1]
            for porta in piso.get("portas_internas", []):
                resultado[porta["id"]] = {
                    "id": porta["id"], "tipo": "porta",
                    "zonas": list(porta["zonas_conectadas"]),
                    "area_maxima_m2": porta["largura_m"] * porta["altura_m"],
                    "estado": "fechada", "fracao_aberta": 0.0}
            for orientacao in ("norte", "sul", "leste", "oeste"):
                for indice in range(len(cfg["inicio_fachada_9m_m"])):
                    identificador = "entidade:{}/{}/janela/{}-{}".format(
                        codigo, nivel, orientacao, indice + 1)
                    resultado[identificador] = {
                        "id": identificador, "tipo": "janela",
                        "zonas": [],
                        "area_maxima_m2": cfg["largura_m"] * cfg["altura_m"],
                        "patch_cfd_individual": _patch_janela(
                            codigo, nivel, orientacao, indice + 1),
                        "estado": "fechada", "fracao_aberta": 0.0,
                        "fracao_solar_transmitida": 1.0}
    return resultado


def _patch_janela(codigo, nivel, orientacao, indice):
    """Nome de patch de uma base criada com --individuais."""
    sufixo_piso = "_" + nivel if codigo == "c" else ""
    return "casa_{}_janela_{}{}_{}".format(
        codigo.upper(), orientacao, sufixo_piso, indice)


def carrega_configuracao(caminho=None):
    """Aplica sobrescritas de cenario e devolve todas as aberturas nomeadas.

    Formato minimo::

      {"aberturas": {"entidade:a/terreo/janela/norte-1":
          {"estado": "aberta", "fracao_aberta": 0.5,
           "fracao_solar_transmitida": 1.0}}}
    """
    catalogo = catalogo_e4()
    if caminho is None:
        return catalogo
    with open(caminho) as arq:
        entrada = json.load(arq)
    sobrescritas = entrada.get("aberturas", {})
    if not isinstance(sobrescritas, dict):
        raise ValueError("aberturas deve ser objeto por ID")
    for identificador, dado in sobrescritas.items():
        if identificador not in catalogo or not isinstance(dado, dict):
            raise ValueError("abertura desconhecida: " + identificador)
        estado = dado.get("estado")
        if estado not in ("aberta", "fechada"):
            raise ValueError("estado invalido em " + identificador)
        fracao = dado.get("fracao_aberta", 1.0 if estado == "aberta" else 0.0)
        if not isinstance(fracao, (int, float)) or not math.isfinite(fracao) or not 0 <= fracao <= 1:
            raise ValueError("fracao_aberta invalida em " + identificador)
        if estado == "fechada" and fracao != 0:
            raise ValueError("abertura fechada exige fracao_aberta 0 em " + identificador)
        solar = dado.get("fracao_solar_transmitida", 1.0)
        if "fracao_solar_transmitida" in dado and catalogo[identificador]["tipo"] != "janela":
            raise ValueError("somente janela recebe fracao_solar_transmitida: " + identificador)
        if (not isinstance(solar, (int, float)) or not math.isfinite(solar) or
                not 0 <= solar <= 1):
            raise ValueError("fracao_solar_transmitida invalida em " + identificador)
        catalogo[identificador]["estado"] = estado
        catalogo[identificador]["fracao_aberta"] = float(fracao)
        if catalogo[identificador]["tipo"] == "janela":
            catalogo[identificador]["fracao_solar_transmitida"] = float(solar)
    return catalogo


def ativas(catalogo):
    """Arestas fisicamente abertas; fechadas nao entram na rede de ar."""
    return [dado for _, dado in sorted(catalogo.items())
            if dado["estado"] == "aberta" and dado["fracao_aberta"] > 0]


def janelas_por_patch(catalogo):
    """Indexa cada patch individual pela configuracao de sua janela."""
    resultado = {}
    for dado in catalogo.values():
        if dado["tipo"] == "janela":
            resultado[dado["patch_cfd_individual"]] = dado
    return resultado


def main():
    caminho = sys.argv[1] if len(sys.argv) == 2 else None
    if len(sys.argv) > 2:
        raise SystemExit("uso: configuracao_aberturas.py [cenario.json]")
    configuracao = carrega_configuracao(caminho)
    print(json.dumps({"aberturas": configuracao, "ativas": ativas(configuracao)},
                     indent=2, sort_keys=True))


if __name__ == "__main__":
    main()

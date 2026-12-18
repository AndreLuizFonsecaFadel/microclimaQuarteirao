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
import identificadores_e4 as ids


# HIPOTESE: valor inicial usual para uma abertura de borda viva. O cenario
# pode sobrescreve-lo por janela; nenhum resultado e validado com este valor.
COEFICIENTE_DESCARGA_PADRAO = 0.60


# A numeracao vem de gera_janelas_piloto.janelas(): nas fachadas norte/sul,
# indice 1 e a primeira caixa no eixo oeste--leste; nas leste/oeste, no eixo
# sul--norte. O mapa liga a abertura ao quadrante geometricamente contiguo.
_QUADRANTE_POR_JANELA = {
    "norte": ("noroeste", "nordeste"),
    "sul": ("sudoeste", "sudeste"),
    "leste": ("sudeste", "nordeste"),
    "oeste": ("sudoeste", "noroeste")}


def _arquitetura():
    with open(os.path.join(RAIZ, "geometria", "arquitetura_e4.json")) as arq:
        return json.load(arq)


def _zona_d101(codigo, nivel, orientacao, indice):
    """Zona semantica sob a janela individual da geometria E4 atual."""
    try:
        quadrante = _QUADRANTE_POR_JANELA[orientacao][indice - 1]
    except (KeyError, IndexError):
        raise ValueError("janela sem quadrante D101: {}-{}".format(
            orientacao, indice))
    return ids.zona_id(codigo, nivel, quadrante)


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
                    "coeficiente_descarga": COEFICIENTE_DESCARGA_PADRAO,
                    "estado": "fechada", "fracao_aberta": 0.0}
            for orientacao in ("norte", "sul", "leste", "oeste"):
                for indice in range(len(cfg["inicio_fachada_9m_m"])):
                    identificador = "entidade:{}/{}/janela/{}-{}".format(
                        codigo, nivel, orientacao, indice + 1)
                    resultado[identificador] = {
                        "id": identificador, "tipo": "janela",
                        "zonas": [_zona_d101(codigo, nivel, orientacao,
                                               indice + 1)],
                        "zona_d101": _zona_d101(codigo, nivel, orientacao,
                                                  indice + 1),
                        "zona_modelo": (codigo.upper() if codigo != "c"
                                        else "C/" + nivel),
                        "area_maxima_m2": cfg["largura_m"] * cfg["altura_m"],
                        "patch_cfd_individual": _patch_janela(
                            codigo, nivel, orientacao, indice + 1),
                        "estado": "fechada", "fracao_aberta": 0.0,
                        "coeficiente_descarga": COEFICIENTE_DESCARGA_PADRAO,
                        "fracao_solar_transmitida": 1.0}
        for vertical in apartamento.get("componentes_verticais", []):
            if vertical.get("tipo") != "escada":
                continue
            caixa = vertical["caixa_local_m"]
            # HIPOTESE: a area livre equivalente e a projecao horizontal da
            # caixa da escada; deve ser calibrada antes de uso preditivo.
            resultado[vertical["id"]] = {
                "id": vertical["id"], "tipo": "escada",
                "zonas": [vertical["zona_inferior"], vertical["zona_superior"]],
                "area_maxima_m2": (caixa[2] - caixa[0]) * (caixa[3] - caixa[1]),
                "coeficiente_descarga": COEFICIENTE_DESCARGA_PADRAO,
                "estado": "fechada", "fracao_aberta": 0.0}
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
    padrao_abertura = entrada.get("padrao_abertura", {})
    if not isinstance(padrao_abertura, dict):
        raise ValueError("padrao_abertura deve ser objeto")
    if entrada.get("todas_abertas", False):
        if not isinstance(entrada["todas_abertas"], bool):
            raise ValueError("todas_abertas deve ser booleano")
        sobrescritas = dict(sobrescritas)
        for identificador in catalogo:
            padrao = {"estado": "aberta"}
            padrao.update(padrao_abertura)
            padrao.update(sobrescritas.get(identificador, {}))
            sobrescritas[identificador] = padrao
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
        cd = dado.get("coeficiente_descarga", COEFICIENTE_DESCARGA_PADRAO)
        if "fracao_solar_transmitida" in dado and catalogo[identificador]["tipo"] != "janela":
            raise ValueError("somente janela recebe fracao_solar_transmitida: " + identificador)
        if (not isinstance(solar, (int, float)) or not math.isfinite(solar) or
                not 0 <= solar <= 1):
            raise ValueError("fracao_solar_transmitida invalida em " + identificador)
        if (not isinstance(cd, (int, float)) or not math.isfinite(cd) or
                not 0 < cd <= 1):
            raise ValueError("coeficiente_descarga invalido em " + identificador)
        catalogo[identificador]["estado"] = estado
        catalogo[identificador]["fracao_aberta"] = float(fracao)
        catalogo[identificador]["coeficiente_descarga"] = float(cd)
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


def manifesto_cfd(catalogo, areas_malha_m2):
    """Contrato das janelas abertas para o adaptador CFD de massa.

    Apenas janelas exteriores abertas recebem um patch de massa. A fracao
    aberta reduz a area efetiva da lei de orificio, sem exigir nova malha.
    ``areas_malha_m2`` deve vir do artefato de malha criado para este caso.
    """
    saida = []
    for dado in ativas(catalogo):
        if dado["tipo"] != "janela":
            continue
        patch = dado["patch_cfd_individual"]
        if patch not in areas_malha_m2 or areas_malha_m2[patch] <= 0.0:
            raise ValueError("area de malha ausente para " + patch)
        area = float(areas_malha_m2[patch])
        saida.append({
            "id": dado["id"], "patch_cfd": patch,
            "zona_d101": dado["zona_d101"],
            "zona_modelo": dado["zona_modelo"],
            "adaptador_zona": "legado-agregado",
            "area_malha_m2": area,
            "fracao_aberta": dado["fracao_aberta"],
            "area_efetiva_m2": area * dado["fracao_aberta"],
            "coeficiente_descarga": dado["coeficiente_descarga"],
            "fracao_solar_transmitida": dado["fracao_solar_transmitida"]})
    return saida


def arestas_internas(catalogo):
    """Portas e escadas abertas serializadas para a mesma rede de pressao."""
    saida = []
    for dado in ativas(catalogo):
        if dado["tipo"] not in ("porta", "escada"):
            continue
        saida.append({"id": dado["id"], "tipo": dado["tipo"],
                      "zona_a": dado["zonas"][0], "zona_b": dado["zonas"][1],
                      "area_efetiva_m2": (dado["area_maxima_m2"] *
                                            dado["fracao_aberta"]),
                      "fracao_aberta": dado["fracao_aberta"],
                      "coeficiente_descarga": dado["coeficiente_descarga"]})
    return saida


def main():
    caminho = sys.argv[1] if len(sys.argv) == 2 else None
    if len(sys.argv) > 2:
        raise SystemExit("uso: configuracao_aberturas.py [cenario.json]")
    configuracao = carrega_configuracao(caminho)
    print(json.dumps({"aberturas": configuracao, "ativas": ativas(configuracao)},
                     indent=2, sort_keys=True))


if __name__ == "__main__":
    main()

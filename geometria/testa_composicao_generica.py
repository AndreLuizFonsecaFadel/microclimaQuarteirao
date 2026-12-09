#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Prova que o D101 serve a composicoes alem do E4.

Monta, so em memoria, uma arquitetura com tres edificios de plantas
diferentes (porao, terreo com corredor, andares, sotao, duplex e dois
apartamentos), valida pelo mesmo caminho do E4 e confere identidade,
nomes de execucao e independencia da ordem das listas.
"""
from __future__ import print_function

import copy
import json
import os
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
sys.path.insert(0, os.path.join(AQUI, "..", "microclimaQuarteiraoCpp", "execucao"))
import identificadores_e4 as d101
import valida_arquitetura_e4 as arq
import valida_rede_multizona as rede

with open(arq.PARAMETROS) as _arquivo:
    PARAMETROS = json.load(_arquivo)["parametros"]
LAJE = PARAMETROS["espessura_laje_m"]["valor"]


def exige(condicao, mensagem):
    if not condicao:
        raise AssertionError(mensagem)


def rejeita(funcao, trecho):
    try:
        funcao()
    except ValueError as erro:
        exige(trecho in str(erro), "mensagem inesperada: " + str(erro))
        return
    raise AssertionError("aceitou o invalido: " + trecho)


def pavimento(ed, nome, cota, altura, largura, profundidade, com_corredor):
    """Piso retangular; com corredor, uma faixa de 2 m e duas salas."""
    base = "{}/{}".format(ed, nome)
    if not com_corredor:
        zonas = [("unico", [0.0, 0.0, largura, profundidade])]
        paredes, portas = [], []
    else:
        meio = largura / 2.0
        zonas = [("corredor-1", [0.0, 0.0, largura, 2.0]),
                 ("sala-1", [0.0, 2.0, meio, profundidade]),
                 ("sala-2", [meio, 2.0, largura, profundidade])]
        pares = [("corredor-1", "sala-1", [0.0, 2.0, meio, 2.0], [meio / 2.0, 2.0]),
                 ("corredor-1", "sala-2", [meio, 2.0, largura, 2.0], [meio + meio / 2.0, 2.0]),
                 ("sala-1", "sala-2", [meio, 2.0, meio, profundidade], [meio, 6.0])]
        paredes, portas = [], []
        for a, b, segmento, centro in pares:
            ligadas = ["zona:{}/{}".format(base, a), "zona:{}/{}".format(base, b)]
            paredes.append({"id": "entidade:{}/parede-interna/{}-{}".format(base, a, b),
                            "zonas_conectadas": ligadas, "segmento_local_m": segmento})
            portas.append({"id": "entidade:{}/porta/{}-{}".format(base, a, b),
                           "zonas_conectadas": ligadas, "largura_m": 0.9,
                           "altura_m": 2.1, "centro_local_m": centro})
    return {"id": "piso:" + base, "cota_piso_m": cota, "altura_livre_m": altura,
            "zonas": [{"id": "zona:{}/{}".format(base, n), "retangulo_local_m": r}
                      for n, r in zonas],
            "paredes_internas": paredes, "portas_internas": portas}


def laje(ed, de, para, zona_de, zona_para, cota, largura, profundidade):
    return {"id": "entidade:{}/{}/laje/para-{}".format(ed, de, para), "tipo": "laje",
            "zona_inferior": "zona:{}/{}/{}".format(ed, de, zona_de),
            "zona_superior": "zona:{}/{}/{}".format(ed, para, zona_para),
            "retangulo_local_m": [0.0, 0.0, largura, profundidade],
            "espessura_m": LAJE, "cota_inferior_m": cota}


def composicao():
    # predio-17: 8 x 10; porao (cota negativa), terreo com corredor, andar-1 e
    # sotao mais baixo. Dois apartamentos: o duplex ocupa porao+terreo; o
    # outro, andar-1+sotao, e a laje atravessa de um apartamento a outro.
    predio = {"id": "edificio:predio-17", "envelope_local_m": [8.0, 10.0],
              "apartamentos": [
                  {"id": "apartamento:predio-17/inferior", "pisos": [
                      pavimento("predio-17", "porao", -2.5, 2.3, 8.0, 10.0, False),
                      pavimento("predio-17", "terreo", 0.0, 2.8, 8.0, 10.0, True)],
                   "componentes_verticais": [
                       laje("predio-17", "porao", "terreo", "unico", "sala-1", -0.2, 8.0, 10.0)]},
                  {"id": "apartamento:predio-17/superior", "pisos": [
                      pavimento("predio-17", "andar-1", 3.0, 2.8, 8.0, 10.0, True),
                      pavimento("predio-17", "sotao", 6.0, 1.8, 8.0, 10.0, False)],
                   "componentes_verticais": [
                       laje("predio-17", "andar-1", "sotao", "sala-2", "unico", 5.8, 8.0, 10.0),
                       # laje entre apartamentos: terreo (inferior) -> andar-1 (superior)
                       laje("predio-17", "terreo", "andar-1", "sala-1", "sala-1", 2.8, 8.0, 10.0)]}]}
    casa_b = {"id": "edificio:casa-b", "envelope_local_m": [6.0, 6.0],
              "apartamentos": [{"id": "apartamento:casa-b/principal", "pisos": [
                  pavimento("casa-b", "terreo", 0.0, 2.6, 6.0, 6.0, False),
                  pavimento("casa-b", "sotao", 2.8, 1.5, 6.0, 6.0, False)],
                  "componentes_verticais": [
                      laje("casa-b", "terreo", "sotao", "unico", "unico", 2.6, 6.0, 6.0)]}]}
    # Sem envelope nem laje declarados: usa os padroes de parametros.json.
    padrao = PARAMETROS["casa_largura_m"]["valor"], PARAMETROS["casa_profundidade_m"]["valor"]
    casa_c = {"id": "edificio:casa-c",
              "apartamentos": [{"id": "apartamento:casa-c/principal", "pisos": [
                  pavimento("casa-c", "terreo", 0.0, 2.8, padrao[0], padrao[1], False)]}]}
    return {"versao": "arquitetura-parametrica-0.2", "id": "arquitetura:sintetica",
            "limites": {"altera_envelope_externo": False,
                        "gera_grupos_fisicos_salome": False,
                        "gera_patches_openfoam": False},
            "edificios": [predio, casa_b, casa_c]}


def main():
    dados = composicao()
    entidades = arq.valida(dados, PARAMETROS)
    contrato = arq.rede_da_arquitetura(dados, entidades)
    rede.valida(contrato, gramatica=True)

    ids_zonas = sorted(z["id"] for z in contrato["zonas"])
    exige(len(ids_zonas) == 11, "numero de zonas: {}".format(len(ids_zonas)))
    for esperado in ("zona:predio-17/porao/unico", "zona:predio-17/terreo/corredor-1",
                     "zona:predio-17/sotao/unico", "zona:casa-b/sotao/unico",
                     "zona:casa-c/terreo/unico"):
        exige(esperado in ids_zonas, "zona ausente: " + esperado)
    exige(any(e["tipo"] == "laje" and set(e["zonas_conectadas"]) ==
              set(["zona:predio-17/terreo/sala-1", "zona:predio-17/andar-1/sala-1"])
              for e in contrato["entidades"]), "laje entre apartamentos")
    exige(len(contrato["apartamentos"]) == 4, "apartamentos")

    # Nome de execucao: unico, sem quadrante, ida e volta exatas.
    nomes = [d101.nome_execucao(i) for i in ids_zonas]
    exige(len(set(nomes)) == len(nomes), "nome de execucao repetido")
    exige(all("_q" not in n for n in nomes), "quadrante em nome de execucao")
    exige([d101.zona_de_nome_execucao(n) for n in nomes] == ids_zonas, "ida e volta")
    do_predio = "zona:predio-17/terreo/corredor-1"
    exige(d101.zona_de_apelido("predio-17", d101.nome_execucao(do_predio)) == do_predio,
          "apelido novo")
    rejeita(lambda: d101.zona_de_apelido("casa-b", d101.nome_execucao(do_predio)),
            "outra casa")

    # A identidade nao depende da ordem das listas.
    embaralhado = copy.deepcopy(contrato)
    for chave in ("edificios", "apartamentos", "pisos", "zonas", "entidades"):
        embaralhado[chave].reverse()
    exige(rede.serializa_grafo(contrato) == rede.serializa_grafo(embaralhado),
          "grafo depende da ordem")
    topologia = json.loads(rede.serializa_grafo(contrato))
    exige(len(topologia["nos"]) == 11 + 1, "nos do grafo")

    # Rotulos humanos.
    mapa = d101.normaliza_rotulos(["Porão", "Térreo", "1º andar", "Sótão", "Corredor 1"])
    exige(mapa == {"Porão": "porao", "Térreo": "terreo", "1º andar": "n1-andar",
                   "Sótão": "sotao", "Corredor 1": "corredor-1"}, str(mapa))
    rejeita(lambda: d101.normaliza_rotulos(["Térreo", "TERREO"]), "colidem")

    # O que a gramatica e a validacao rejeitam.
    def com(alteracao):
        copia = composicao()
        alteracao(copia)
        arq.valida(copia, PARAMETROS)

    rejeita(lambda: com(lambda d: d["edificios"][1]["apartamentos"][0]["pisos"][0]
                        .update({"id": "piso:casa-b/Terreo"})), "piso")
    rejeita(lambda: com(lambda d: d["edificios"][1]["apartamentos"][0]["pisos"][0]
                        .update({"id": "piso:predio-17/porao2"})), "nao pertence")
    rejeita(lambda: com(lambda d: d["edificios"][1]["apartamentos"][0]["pisos"][0]
                        .update({"id": "piso:casa-b/sotao"})), "duplicado")
    rejeita(lambda: com(lambda d: d["edificios"][1]["apartamentos"][0]["pisos"][1]
                        .update({"cota_piso_m": -1.0})), "nao esta acima")
    rejeita(lambda: com(lambda d: d["edificios"][0]["apartamentos"][0]["pisos"][0]
                        .update({"planta_local_m": [8.0, 9.0]})), "fora do envelope")
    rejeita(lambda: com(lambda d: d["edificios"][2].update({"id": "edificio:dominio"})),
            "reservado")
    rejeita(lambda: d101.analisa_id("zona:a/terreo"), "gramatica")
    print("ok")


if __name__ == "__main__":
    main()

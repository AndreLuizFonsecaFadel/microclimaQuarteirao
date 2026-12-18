#!/usr/bin/env python3
"""Ensaios controlados de ventilacao para janelas, portas e escada.

As pressoes externas sao propositalmente impostas: +10 Pa (barlavento),
+2 Pa (lateral) e -5 Pa (sotavento/protegido). Elas exercitam a topologia da
rede e a transferencia termica; nao sao pressoes medidas nem saida de CFD.
Cada abertura exterior precisa de outra abertura exterior na mesma componente
para fechar massa. Por isso os tres primeiros ensaios incluem uma abertura de
referencia de saida, ainda que o elemento sob observacao seja uma unica janela.
"""
from __future__ import print_function

import copy
import os
import sys

RAIZ = os.path.normpath(os.path.join(os.path.dirname(__file__), "../.."))
sys.path.insert(0, os.path.join(RAIZ, "termica"))
sys.path.insert(0, os.path.join(RAIZ, "geometria"))
import aberturas
import external_coupled_python as externo
import gera_contrato_d101
import identificadores_e4 as ids
import multizona_quadrantes


RHO = 1.2
CD = 0.60
TEMPERATURA_ENTRADA_K = 320.0
TEMPERATURA_BASE_K = 300.0


def falha(condicao, mensagem):
    if not condicao:
        raise AssertionError(mensagem)


def externa(nome, zona, pressao):
    return {"nome": nome, "zona": zona, "pressao_externa_Pa": pressao,
            "area_m2": 1.0, "cd": CD, "rho_kg_m3": RHO}


def interna(nome, zona_a, zona_b, area):
    return {"nome": nome, "zona_a": zona_a, "zona_b": zona_b,
            "area_m2": area, "cd": CD, "rho_kg_m3": RHO}


def contrato_termico(zonas, externas, internas, rede, temperatura_entrada):
    """Constroi contrato D101 minimo e injeta a rede calculada na troca."""
    contrato = gera_contrato_d101.gera(
        {"zonas": [{"id": z, "volume_ar_m3": 60.0} for z in zonas],
         "entidades": []},
        [{"zona": z, "tipo": "parede", "orientacao": "norte",
          "area_m2": 12.0, "patch": "parede-{}".format(i)}
         for i, z in enumerate(zonas)])
    por_nome = dict((x["nome"], x) for x in contrato["casas"][0]["zonas"])
    por_patch = dict((x["nome"], {"zona_d101": x["zona"]})
                     for x in externas)
    vazoes = dict((x["nome"], x["vazao_entrando_kg_s"])
                   for x in rede["aberturas"])
    externo.aplica_ventilacao_aberturas(
        contrato, {"por_patch": por_patch, "vazoes": vazoes,
                   "temperatura_externa": dict((x["nome"], temperatura_entrada)
                                                 for x in externas)})
    fluxo_interno = dict((x["nome"], x["vazao_a_para_b_kg_s"])
                          for x in rede["aberturas_internas"])
    contrato["casas"][0]["aberturas_ar"] = [
        {"nome": x["nome"],
         "zona_a": ids.nome_execucao(x["zona_a"]),
         "zona_b": ids.nome_execucao(x["zona_b"]),
         "vazao_massa_kg_s": fluxo_interno[x["nome"]]}
        for x in internas]
    resultado = multizona_quadrantes.resolve(contrato["casas"][0])
    return resultado, por_nome


def executa(nome, zonas, externas, internas, entradas_esperadas,
            internas_esperadas):
    rede = aberturas.resolve_rede_pressao(zonas, externas, internas)
    massas = dict((z, 0.0) for z in zonas)
    for x in rede["aberturas"]:
        massas[x["zona"]] += x["vazao_entrando_kg_s"]
    for x in rede["aberturas_internas"]:
        massas[x["zona_a"]] -= x["vazao_a_para_b_kg_s"]
        massas[x["zona_b"]] += x["vazao_a_para_b_kg_s"]
    falha(max(abs(v) for v in massas.values()) < 1e-9,
          nome + ": massa nao conservada")
    fluxo_externo = dict((x["nome"], x["vazao_entrando_kg_s"])
                          for x in rede["aberturas"])
    fluxo_interno = dict((x["nome"], x["vazao_a_para_b_kg_s"])
                          for x in rede["aberturas_internas"])
    for abertura in entradas_esperadas:
        falha(fluxo_externo[abertura] > 0.0,
              nome + ": entrada esperada nao entrou: " + abertura)
    for abertura in set(fluxo_externo) - set(entradas_esperadas):
        falha(fluxo_externo[abertura] < 0.0,
              nome + ": saida esperada nao saiu: " + abertura)
    for abertura in internas_esperadas:
        falha(fluxo_interno[abertura] > 0.0,
              nome + ": caminho interno nao seguiu A->B: " + abertura)
    quente, _ = contrato_termico(zonas, externas, internas, rede,
                                  TEMPERATURA_ENTRADA_K)
    neutro, _ = contrato_termico(zonas, externas, internas, rede,
                                  TEMPERATURA_BASE_K)
    tq = dict((z["nome"], z["temperatura_ar_interno_K"])
              for z in quente["zonas"])
    tn = dict((z["nome"], z["temperatura_ar_interno_K"])
              for z in neutro["zonas"])
    execucao_entrada = ids.nome_execucao(
        next(x["zona"] for x in externas if x["nome"] == entradas_esperadas[0]))
    falha(tq[execucao_entrada] > tn[execucao_entrada],
          nome + ": entrada quente nao alterou a zona de entrada")
    return (sum(abs(x) for x in fluxo_externo.values()),
            max(tq[k] - tn[k] for k in tq), fluxo_externo, fluxo_interno)


def main():
    a_nw = "zona:a/terreo/noroeste"
    a_sw = "zona:a/terreo/sudoeste"
    a_ne = "zona:a/terreo/nordeste"
    a_se = "zona:a/terreo/sudeste"
    c_se = "zona:c/terreo/sudeste"
    c_sw = "zona:c/terreo/sudoeste"
    c_sup_sw = "zona:c/superior/sudoeste"
    ensaios = [
        ("1-protegida", [a_nw, a_sw],
         [externa("janela_protegida_norte", a_nw, -5.0),
          externa("referencia_frontal_sul", a_sw, 10.0)],
         [interna("porta_oeste", a_sw, a_nw, 0.8 * 2.1)],
         ["referencia_frontal_sul"], ["porta_oeste"]),
        ("2-lateral", [a_ne, a_se],
         [externa("janela_lateral_leste", a_se, 2.0),
          externa("referencia_protegida_norte", a_ne, -5.0)],
         [interna("porta_leste", a_se, a_ne, 0.8 * 2.1)],
         ["janela_lateral_leste"], ["porta_leste"]),
        ("3-frontal", [a_nw, a_sw],
         [externa("janela_frontal_sul", a_sw, 10.0),
          externa("referencia_protegida_norte", a_nw, -5.0)],
         [interna("porta_oeste", a_sw, a_nw, 0.8 * 2.1)],
         ["janela_frontal_sul"], ["porta_oeste"]),
        ("4-frontal-porta-janela", [a_se, a_sw],
         [externa("janela_frontal_sul", a_se, 10.0),
          externa("janela_lateral_oeste", a_sw, -5.0)],
         [interna("porta_sul", a_se, a_sw, 0.8 * 2.1)],
         ["janela_frontal_sul"], ["porta_sul"]),
        ("5-frontal-porta-escada-superior", [c_se, c_sw, c_sup_sw],
         [externa("janela_frontal_terreo_sul", c_se, 10.0),
          externa("janela_superior_oeste", c_sup_sw, -5.0)],
         [interna("porta_terreo_sul", c_se, c_sw, 0.8 * 2.1),
          interna("escada_principal", c_sw, c_sup_sw, 1.0 * 4.0)],
         ["janela_frontal_terreo_sul"],
         ["porta_terreo_sul", "escada_principal"])]
    print("ensaio;vazao_total_kg_s;deltaT_max_K")
    for ensaio in ensaios:
        total, delta, _, _ = executa(*ensaio)
        print("{};{:.9f};{:.9f}".format(ensaio[0], total, delta))
    print("OK: cinco caminhos conservam massa e transferem calor ao no D101")


if __name__ == "__main__":
    main()

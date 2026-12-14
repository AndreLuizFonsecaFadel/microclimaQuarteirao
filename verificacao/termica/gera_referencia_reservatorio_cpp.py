#!/usr/bin/env python3
"""Referencia do solver de zonas para a zona-reservatorio e a zona enterrada.

Complementa ``gera_referencia_zonas_cpp.py`` (que nao se regenera: as
referencias legadas ficam byte a byte). Exercita as duas extensoes do nucleo:

  * ``temperatura_ar_imposta_K`` (registro ``arfixo``): o ar da zona e a
    temperatura imposta, sem balanco nem capacidade. E o solo profundo sob um
    patch de grama, asfalto ou calcada;
  * zona sem superficie externa e sem renovacao de ar (porao enterrado): a
    temperatura externa nao entra no balanco.

O Python (``termica/multizona_quadrantes.py``) e o oraculo; o formato e o de
``gera_referencia_zonas_cpp.py``. Uso: gera_referencia_reservatorio_cpp.py
"""
import copy
import os
import random
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.normpath(os.path.join(AQUI, "..", ".."))
sys.path.insert(0, AQUI)
sys.path.insert(0, os.path.join(RAIZ, "termica"))
sys.path.insert(0, os.path.join(RAIZ, "geometria"))
sys.path.insert(0, os.path.join(RAIZ, "microclimaQuarteiraoCpp", "execucao"))
import gera_contrato_d101 as contrato_d101
import gera_referencia_zonas_cpp as base
import composicao_termica
import testa_composicao_termica as matriz

SAIDA = os.path.join(RAIZ, "microclimaQuarteiraoCpp", "testes", "dados",
                     "referencia_zonas_reservatorio.txt")
T_SOLO_K = 293.15


def laje_de_solo(nome, patch, area, k, capacidade, h_interno=1000.0):
    """Placa de solo ligada ao CFD pelo patch; a face interna fala com o reservatorio.

    A orientacao nao e "solo": a face externa troca com o ar do CFD (so a
    orientacao "solo" tira o componente da area externa da zona).
    """
    componente = {
        "nome": nome, "tipo": "piso", "orientacao": "terreno", "area_m2": area,
        "patch_cfd": patch, "temperatura_externa_K": T_SOLO_K,
        "resistencia_condutiva_m2K_W": k, "capacidade_areal_J_m2K": capacidade,
        "h_interno_W_m2K": h_interno, "emissividade_interna": 0.9,
        "irradiancia_solar_W_m2": 0.0, "transmitancia_solar": 0.0,
        "absortancia_solar_externa": 0.6, "h_externo_W_m2K": 5.0,
        "fluxo_lw_externo_W_m2": 0.0, "emissividade_externa": 0.9}
    return componente


def casa_solo():
    _, condicoes = contrato_d101.prototipos()
    condicoes.update({"renovacoes_ar_h": 0.0, "temperatura_ar_imposta_K": T_SOLO_K})
    return {"nome": "solo", "troca_ar_interzonal_kg_s": 0.0,
            "acoplamentos_interzonais": [],
            "zonas": [{"nome": "solo_mistura", "fatia": 0, "volume_ar_m3": 1.0,
                       "condicoes_zona": condicoes, "componentes": [
                           laje_de_solo("grama", "terreno_grama", 9.0e4, 0.15, 3.0e5),
                           laje_de_solo("asfalto", "rua_asfalto", 4.0e3, 0.10, 2.0e5),
                           laje_de_solo("calcada", "calcada", 1.5e3, 0.12, 2.5e5)]}]}


def casa_porao():
    achados, condicoes = contrato_d101.prototipos()
    terreo_cond = copy.deepcopy(condicoes)
    porao_cond = copy.deepcopy(condicoes)
    porao_cond["renovacoes_ar_h"] = 0.0
    porao_cond["fracao_janela_area_piso"] = 0.0

    def com(proto, nome, orientacao, area, **mais):
        c = copy.deepcopy(proto)
        c.update({"nome": nome, "orientacao": orientacao, "area_m2": area})
        c.update(mais)
        return c

    paredes = [com(achados["parede"], "parede_" + o, o, 20.0,
                   temperatura_externa_K=T_SOLO_K + 8.0)
               for o in ("norte", "sul")]
    terreo = {"nome": "terreo", "fatia": 0, "volume_ar_m3": 150.0,
              "condicoes_zona": terreo_cond,
              "componentes": paredes + [com(achados["telhado"], "telhado", "telhado_leste", 60.0,
                                            temperatura_externa_K=T_SOLO_K + 10.0)]}
    enterrada = [
        com(achados["parede"], "parede_enterrada_" + o, "solo", 18.0,
            absortancia_solar_externa=0.0, irradiancia_solar_W_m2=0.0,
            h_externo_W_m2K=1000.0, temperatura_externa_K=T_SOLO_K)
        for o in ("norte", "sul", "leste", "oeste")]
    enterrada.append(com(achados["piso"], "piso_solo", "solo", 60.0,
                         temperatura_externa_K=T_SOLO_K))
    porao = {"nome": "porao", "fatia": 1, "volume_ar_m3": 150.0,
             "condicoes_zona": porao_cond, "componentes": enterrada}
    laje = {"nome": "laje_porao_terreo", "zona_a": "porao", "zona_b": "terreo",
            "area_m2": 60.0, "resistencia_condutiva_m2K_W": 0.1142857143,
            "capacidade_areal_J_m2K": 4.0e5, "h_zona_a_W_m2K": 3.0,
            "h_zona_b_W_m2K": 2.0, "emissividade_zona_a": 0.9,
            "emissividade_zona_b": 0.9}
    return {"nome": "predio", "troca_ar_interzonal_kg_s": 0.0,
            "zonas": [porao, terreo], "acoplamentos_interzonais": [laje]}


def com_fluxos(casa, rng, t_ceu=285.0):
    """Fluxos do CFD sorteados, como o acoplamento os entrega."""
    return base.acopla(casa, rng, t_ceu)


def main():
    rng = random.Random(20261215)
    out = []
    n = 0

    def ident(rotulo):
        nonlocal n
        n += 1
        return "%03d_%s" % (n, rotulo)

    solo = casa_solo()
    for rotulo, caso in (("solo_perm_bruto", solo),
                         ("solo_perm_acoplado", com_fluxos(solo, rng))):
        base.caso(out, ident(rotulo), caso)
    res = base.caso(out, ident("solo_perm_semente"), com_fluxos(solo, rng))
    estado = base.estado_de(res)
    for passo, dt in enumerate((1.0, 30.0, 300.0, 300.0, 1800.0)):
        res = base.caso(out, ident("solo_trans_passo%d" % passo),
                        com_fluxos(solo, rng, 285.0 - passo), estado, dt)
        estado = base.estado_de(res)

    porao = casa_porao()
    res = base.caso(out, ident("porao_perm"), com_fluxos(porao, rng))
    estado = base.estado_de(res)
    for passo, dt in enumerate((1.0, 60.0, 600.0)):
        res = base.caso(out, ident("porao_trans_passo%d" % passo),
                        com_fluxos(porao, rng), estado, dt)
        estado = base.estado_de(res)
    sem_renov = copy.deepcopy(porao)
    sem_renov["zonas"][1]["condicoes_zona"]["ganho_interno_convectivo_W"] = 300.0
    base.caso(out, ident("porao_ganho_interno_trans"), sem_renov, estado, 300.0)

    # Composicoes da matriz de testes (termica/composicao_termica.py): cada
    # casa composta, com fluxos do CFD sorteados, em permanente e em dois passos
    for nome in ("completa", "predio_com_porao", "casa_b_sem_sotao"):
        contrato = composicao_termica.compoe(matriz.monta(**matriz.MATRIZ[nome]))
        for casa in contrato["casas"]:
            rotulo = "%s_%s" % (nome, casa["nome"])
            res = base.caso(out, ident(rotulo + "_perm"), com_fluxos(casa, rng))
            estado = base.estado_de(res)
            for passo, dt in enumerate((60.0, 900.0)):
                res = base.caso(out, ident("%s_trans%d" % (rotulo, passo)),
                                com_fluxos(casa, rng), estado, dt)
                estado = base.estado_de(res)

    # Recusas: o Python recusa e o C++ tem de recusar tambem
    e = copy.deepcopy(porao)
    e["zonas"][0]["condicoes_zona"]["renovacoes_ar_h"] = 1.0
    base.caso(out, ident("erro_porao_enterrado_com_renovacao"), e)

    e = copy.deepcopy(solo)
    e["zonas"][0]["condicoes_zona"]["temperatura_ar_imposta_K"] = 100.0
    base.caso(out, ident("erro_ar_imposto_abaixo_da_faixa"), e)

    e = copy.deepcopy(solo)
    e["zonas"][0]["condicoes_zona"]["temperatura_ar_imposta_K"] = 600.0
    base.caso(out, ident("erro_ar_imposto_acima_da_faixa"), e)

    e = copy.deepcopy(solo)
    e["zonas"][0]["componentes"] = []
    base.caso(out, ident("erro_reservatorio_sem_componente"), e)

    os.makedirs(os.path.dirname(SAIDA), exist_ok=True)
    with open(SAIDA, "w") as arq:
        arq.write("\n".join(out) + "\n")
    erros = sum(1 for linha in out if linha == "res erro")
    print("%d casos (%d de erro), %d linhas em %s" % (n, erros, len(out), SAIDA))


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Verificacoes independentes do modelo de zonas D69/D73-D75."""
import copy
import json
import os
import sys


RAIZ = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(RAIZ, "termica"))
import modelo_zona


def perto(a, b, tol, mensagem):
    if abs(a - b) > tol:
        raise AssertionError("{}: {} vs {} (tol {})".format(mensagem, a, b, tol))


def teste_analitico_uma_superficie():
    """Solucao fechada: Text=300 K, ganho=100 W, A=10 m2."""
    componente = {
        "nome": "parede", "tipo": "parede", "orientacao": "norte",
        "area_m2": 10.0, "resistencia_condutiva_m2K_W": 0.5,
        "h_interno_W_m2K": 5.0, "emissividade_interna": 0.9,
        "absortancia_solar_externa": 0.0, "transmitancia_solar": 0.0,
        "temperatura_externa_K": 300.0, "h_externo_W_m2K": 10.0,
        "irradiancia_solar_W_m2": 0.0, "fluxo_lw_externo_W_m2": 0.0
    }
    casa = {
        "nome": "analitica", "volume_ar_m3": 100.0,
        "condicoes_zona": {
            "renovacoes_ar_h": 0.0, "rho_ar_kg_m3": 1.2,
            "cp_ar_J_kgK": 1005.0, "ganho_interno_convectivo_W": 100.0,
            "fracao_solar_transmitida_direta_ao_ar": 0.0,
            "distribuicao_solar_interna": "proporcional_area_opaca"
        },
        "componentes": [componente]
    }
    r = modelo_zona.resolve_casa(casa)
    perto(r["temperatura_ar_interno_K"], 308.0, 1e-6, "T ar analitica")
    perto(r["superficies"][0]["temperatura_face_interna_K"], 306.0, 1e-6,
          "T face interna analitica")
    perto(r["superficies"][0]["temperatura_face_externa_K"], 301.0, 1e-6,
          "T face externa analitica")


def teste_isotermico(caso):
    casa = copy.deepcopy(caso["casas"][0])
    casa["nome"] = "isotermica"
    casa["condicoes_zona"]["ganho_interno_convectivo_W"] = 0.0
    for c in casa["componentes"]:
        c["temperatura_externa_K"] = 300.0
        c["irradiancia_solar_W_m2"] = 0.0
        c["fluxo_lw_externo_W_m2"] = 0.0
    r = modelo_zona.resolve_casa(casa)
    perto(r["temperatura_ar_interno_K"], 300.0, 1e-7, "T ar isotermica")
    for s in r["superficies"]:
        perto(s["temperatura_face_interna_K"], 300.0, 1e-7, "Tsi isotermica")
        perto(s["temperatura_face_externa_K"], 300.0, 1e-7, "Tso isotermica")


def teste_fluxo_externo_direto():
    """O contrato acoplado deve substituir h(Text-Tso) e alfa*G."""
    componente = {
        "nome": "parede", "tipo": "parede", "orientacao": "norte",
        "area_m2": 10.0, "resistencia_condutiva_m2K_W": 0.5,
        "h_interno_W_m2K": 5.0, "emissividade_interna": 0.9,
        "emissividade_externa": 0.9, "absortancia_solar_externa": 0.0,
        "transmitancia_solar": 0.0, "temperatura_externa_K": 300.0,
        "h_externo_W_m2K": 10.0, "irradiancia_solar_W_m2": 0.0,
        "fluxo_lw_externo_W_m2": 0.0,
        "fluxo_conveccao_externo_para_superficie_W_m2": 10.0,
        "fluxo_solar_absorvido_externo_W_m2": 10.0
    }
    casa = {
        "nome": "fluxo_direto", "volume_ar_m3": 100.0,
        "condicoes_zona": {
            "renovacoes_ar_h": 1.0, "rho_ar_kg_m3": 1.2,
            "cp_ar_J_kgK": 1005.0, "ganho_interno_convectivo_W": 0.0,
            "fracao_solar_transmitida_direta_ao_ar": 0.0,
            "distribuicao_solar_interna": "proporcional_area_opaca"
        },
        "componentes": [componente]
    }
    r = modelo_zona.resolve_casa(casa)
    perto(r["superficies"][0]["fluxo_conducao_para_interior_W_m2"], 20.0,
          1e-7, "fluxo externo direto")
    perto(r["balanco"]["residuo_zona_W"], 0.0, 1e-7,
          "balanco com fluxo externo direto")


def teste_abertura_substitui_renovacao_de_fundo():
    componente = {
        "nome": "parede", "tipo": "parede", "orientacao": "norte",
        "area_m2": 10.0, "resistencia_condutiva_m2K_W": 0.5,
        "h_interno_W_m2K": 5.0, "emissividade_interna": 0.9,
        "absortancia_solar_externa": 0.0, "transmitancia_solar": 0.0,
        "temperatura_externa_K": 300.0, "h_externo_W_m2K": 10.0,
        "irradiancia_solar_W_m2": 0.0, "fluxo_lw_externo_W_m2": 0.0
    }
    casa = {
        "nome": "abertura", "volume_ar_m3": 100.0,
        "condicoes_zona": {
            "renovacoes_ar_h": 1.0, "rho_ar_kg_m3": 1.2,
            "cp_ar_J_kgK": 1005.0, "ganho_interno_convectivo_W": 0.0,
            "fracao_solar_transmitida_direta_ao_ar": 0.0,
            "distribuicao_solar_interna": "proporcional_area_opaca",
            "ventilacao_aberturas": {
                "substitui_renovacao_de_fundo": True,
                "renovacoes_residuais_h": 0.0,
                "entradas": [{"vazao_kg_s": 0.1, "temperatura_K": 320.0}]
            }
        },
        "componentes": [componente]
    }
    r = modelo_zona.resolve_casa(casa)
    perto(r["vazao_infiltracao_kg_s"], 0.0, 1e-12,
          "abertura substitui ACH de fundo")
    perto(r["vazao_aberturas_entrando_kg_s"], 0.1, 1e-12,
          "vazao de abertura registrada")
    if r["balanco"]["aberturas_para_ar_W"] <= 0.0:
        raise AssertionError("entrada quente deve aquecer a zona")
    perto(r["balanco"]["residuo_zona_W"], 0.0, 1e-7,
          "balanco com abertura")


def teste_caso_gerado(caso):
    if len(caso["casas"]) != 4:
        raise AssertionError("caso deve conter quatro casas")
    for casa in caso["casas"]:
        controle = casa["controle_geometrico"]
        if not controle["areas_recompostas_conferidas"]:
            raise AssertionError("area nao conferida na casa " + casa["nome"])
        grupos = casa["zonas"] if "zonas" in casa else [casa]
        componentes = [c for grupo in grupos for c in grupo["componentes"]]
        soma_paredes = sum(c["area_m2"] for c in componentes
                           if c["tipo"] in ("parede", "janela"))
        perto(soma_paredes, controle["paredes_medidas_m2"], 1e-5,
              "area de paredes e janelas " + casa["nome"])
        coberturas = [c for c in componentes
                      if c["tipo"] in ("telhado", "laje_cobertura")]
        if casa["nome"] == "D":
            if len(coberturas) != 1 or coberturas[0]["tipo"] != "laje_cobertura":
                raise AssertionError("casa D deve ter somente laje de cobertura exposta")
            perto(coberturas[0]["area_m2"], 108.0, 1e-8,
                  "area da laje exposta da casa D")
        elif len(coberturas) != 2 or any(c["tipo"] != "telhado" for c in coberturas):
            raise AssertionError("casa {} deve manter telhado de duas aguas".format(casa["nome"]))
        r = modelo_zona.resolve_casa(casa)
        if casa["nome"] == "C":
            if [z["nome"] for z in r["zonas"]] != ["terreo", "superior"]:
                raise AssertionError("casa C deve produzir terreo e superior")
            if len(casa["acoplamentos_interzonais"]) != 1:
                raise AssertionError("casa C deve ter uma laje intermediaria")
            perto(casa["acoplamentos_interzonais"][0]["area_m2"], 108.0,
                  1e-8, "area da laje intermediaria")
            perto(casa["zonas"][0]["volume_ar_m3"], 302.4, 1e-8,
                  "volume do terreo")
            perto(casa["zonas"][1]["volume_ar_m3"], 302.4, 1e-8,
                  "volume do superior")
            perto(r["acoplamentos_interzonais"][0]["residuo_conservacao_W"],
                  0.0, 1e-12, "conservacao da laje")
            fluxos_laje = []
            for zona in r["zonas"]:
                face = next(s for s in zona["superficies"]
                            if s["tipo"] == "laje_intermediaria")
                fluxos_laje.append(face["fluxo_conducao_da_laje_para_zona_W_m2"] *
                                   face["area_m2"])
            perto(sum(fluxos_laje), 0.0, 1e-6,
                  "fluxos opostos nas faces da laje")
            zonas_resultado = r["zonas"]
        else:
            zonas_resultado = [r]
        for zona in zonas_resultado:
            if abs(zona["balanco"]["residuo_zona_W"]) > 1e-6:
                raise AssertionError("balanco da zona {} {}".format(
                    casa["nome"], zona.get("nome", "unica")))
            if abs(zona["balanco"]["residuo_radiacao_interna_W"]) > 1e-6:
                raise AssertionError("balanco radiativo {} {}".format(
                    casa["nome"], zona.get("nome", "unica")))


def teste_multizona_isotermico(caso):
    casa = copy.deepcopy(next(c for c in caso["casas"] if c["nome"] == "C"))
    for zona in casa["zonas"]:
        zona["condicoes_zona"]["ganho_interno_convectivo_W"] = 0.0
        for comp in zona["componentes"]:
            comp["temperatura_externa_K"] = 300.0
            comp["irradiancia_solar_W_m2"] = 0.0
            comp["fluxo_lw_externo_W_m2"] = 0.0
    r = modelo_zona.resolve_casa(casa)
    for zona in r["zonas"]:
        perto(zona["temperatura_ar_interno_K"], 300.0, 1e-7,
              "T ar isotermica " + zona["nome"])
    perto(r["acoplamentos_interzonais"][0]["potencia_zona_a_para_zona_b_W"],
          0.0, 1e-6, "fluxo nulo na laje isotermica")


def main():
    caminho = os.path.join(RAIZ, "termica", "caso_permanente_15h.json")
    with open(caminho) as f:
        caso = json.load(f)
    teste_analitico_uma_superficie()
    teste_isotermico(caso)
    teste_fluxo_externo_direto()
    teste_abertura_substitui_renovacao_de_fundo()
    teste_caso_gerado(caso)
    teste_multizona_isotermico(caso)
    print("OK: analitico, isotermico, multizona, fluxo CFD direto, geometria e balancos")
    return 0


if __name__ == "__main__":
    sys.exit(main())

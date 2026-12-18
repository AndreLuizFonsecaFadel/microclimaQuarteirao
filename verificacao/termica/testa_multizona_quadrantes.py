#!/usr/bin/env python3
"""Compara o nucleo multizona com o solver existente e verifica simetria."""
import copy
import os
import sys

RAIZ = os.path.normpath(os.path.join(os.path.dirname(__file__), "../.."))
sys.path.insert(0, os.path.join(RAIZ, "termica"))
import gera_caso_permanente
import modelo_zona
import multizona_quadrantes


def temperaturas(resultado):
    return {z["nome"]: z["temperatura_ar_interno_K"] for z in resultado["zonas"]}


def main():
    caso = gera_caso_permanente.calcula()
    casa = next(c for c in caso["casas"] if c["nome"] == "C")
    casa["troca_ar_interzonal_kg_s"] = 0.0
    referencia = modelo_zona.resolve_casa_multizona(casa, tolerancia=1e-7)
    novo = multizona_quadrantes.resolve(casa, tolerancia=1e-7)
    for nome, t in temperaturas(referencia).items():
        if abs(t - temperaturas(novo)[nome]) > 2e-5:
            raise AssertionError("solucao estacionaria divergente: " + nome)
    estado = modelo_zona.extrai_estado_temico({"casas": [referencia]})["casas"]["C"]
    quente = copy.deepcopy(casa)
    quente["zonas"][0]["condicoes_zona"]["ganho_interno_convectivo_W"] += 500
    r = modelo_zona.resolve_casa_multizona(quente, estado_anterior=estado,
                                           delta_t_s=300, tolerancia=1e-7)
    n = multizona_quadrantes.resolve(quente, estado_anterior=estado,
                                     delta_t_s=300, tolerancia=1e-7)
    for nome, t in temperaturas(r).items():
        if abs(t - temperaturas(n)[nome]) > 2e-6:
            raise AssertionError("solucao transiente divergente: " + nome)
    laje_ref = r["acoplamentos_interzonais"][0]["potencia_zona_a_para_zona_b_W"]
    laje_nova = n["acoplamentos_interzonais"][0]["potencia_a_para_b_W"]
    if abs(laje_ref - laje_nova) > 1e-4:
        raise AssertionError("fluxo de interface divergente")
    invertida = copy.deepcopy(quente)
    lig = invertida["acoplamentos_interzonais"][0]
    lig["zona_a"], lig["zona_b"] = lig["zona_b"], lig["zona_a"]
    for campo in ("h_zona_{}_W_m2K", "emissividade_zona_{}"):
        a, b = campo.format("a"), campo.format("b")
        lig[a], lig[b] = lig[b], lig[a]
    inv = multizona_quadrantes.resolve(invertida, estado_anterior=estado,
                                       delta_t_s=300, tolerancia=1e-7)
    for nome, t in temperaturas(n).items():
        if abs(t - temperaturas(inv)[nome]) > 1e-8:
            raise AssertionError("resultado depende da ordem da interface")
    if abs(laje_nova + inv["acoplamentos_interzonais"][0]["potencia_a_para_b_W"]) > 1e-8:
        raise AssertionError("sinal da interface nao inverteu")
    modelo_base = copy.deepcopy(casa["zonas"][0])
    zonas = []
    for i in range(4):
        z = copy.deepcopy(modelo_base)
        z["nome"] = "q{}".format(i)
        zonas.append(z)
    ligacoes = []
    for i, j in ((0, 1), (0, 2), (1, 3), (2, 3)):
        lig = copy.deepcopy(casa["acoplamentos_interzonais"][0])
        lig["nome"] = "parede_{}_{}".format(i, j)
        lig["zona_a"], lig["zona_b"] = zonas[i]["nome"], zonas[j]["nome"]
        lig["h_zona_b_W_m2K"] = lig["h_zona_a_W_m2K"]
        lig["emissividade_zona_b"] = lig["emissividade_zona_a"]
        ligacoes.append(lig)
    quatro = {"nome": "teste", "zonas": zonas,
              "acoplamentos_interzonais": ligacoes}
    inicial = multizona_quadrantes.resolve(quatro, tolerancia=1e-7)
    ts = list(temperaturas(inicial).values())
    if max(ts) - min(ts) > 1e-8:
        raise AssertionError("quadrantes iguais nao permaneceram simetricos")
    if max(abs(x["potencia_a_para_b_W"])
           for x in inicial["acoplamentos_interzonais"]) > 1e-8:
        raise AssertionError("houve fluxo entre zonas simetricas")
    est = modelo_zona.extrai_estado_temico({"casas": [inicial]})["casas"]["teste"]
    quatro["zonas"][0]["condicoes_zona"]["ganho_interno_convectivo_W"] += 500
    aquecido = multizona_quadrantes.resolve(quatro, estado_anterior=est,
                                            delta_t_s=300, tolerancia=1e-7)
    t = temperaturas(aquecido)
    if not (t["q0"] > t["q1"] > t["q3"] and abs(t["q1"] - t["q2"]) < 1e-8):
        raise AssertionError("resposta dos quadrantes nao respeitou simetria")
    com_ar = copy.deepcopy(quatro)
    com_ar["aberturas_ar"] = [{"nome": "porta_q0_q3", "zona_a": "q0",
                                "zona_b": "q3", "vazao_massa_kg_s": 0.1}]
    com_fluxo_ar = multizona_quadrantes.resolve(
        com_ar, estado_anterior=est, delta_t_s=300, tolerancia=1e-7)
    ta = temperaturas(com_fluxo_ar)
    if not (ta["q0"] < t["q0"] and ta["q3"] > t["q3"]):
        raise AssertionError("abertura de ar nao transferiu calor no sentido esperado")
    print("OK: solver multizona reproduz duas zonas e conserva interface")


if __name__ == "__main__":
    main()

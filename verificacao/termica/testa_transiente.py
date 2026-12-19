#!/usr/bin/env python3
"""Verifica armazenamento termico e evolucao entre passos implicitos."""
import copy
import json
import os
import sys
import tempfile


RAIZ = os.path.normpath(os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(RAIZ, "termica"))
sys.path.insert(0, os.path.join(RAIZ, "execucao"))
import gera_caso_permanente
import modelo_zona
import forcantes_solares
import prepara_amanhecer


def temperaturas_ar(resultado):
    saida = {}
    for casa in resultado["casas"]:
        if "zonas" in casa:
            for zona in casa["zonas"]:
                saida[(casa["nome"], zona["nome"])] = (
                    zona["temperatura_ar_interno_K"])
        else:
            saida[(casa["nome"], None)] = casa["temperatura_ar_interno_K"]
    return saida


def testa_amanhecer(caso):
    with tempfile.TemporaryDirectory() as pasta:
        base = os.path.join(pasta, "base")
        destino = os.path.join(pasta, "saida")
        for nome in ("0", "constant", "system"):
            os.makedirs(os.path.join(base, nome))
        contrato = copy.deepcopy(caso)
        contrato["janelas_reais"] = True
        with open(os.path.join(base, "caso_janelas.json"), "w") as f:
            json.dump(contrato, f)
        with open(os.path.join(base, "0", "T"), "w") as f:
            f.write("internalField uniform 303.15;\nvalue uniform 315.15;\n")
        with open(os.path.join(base, "system", "controlDict"), "w") as f:
            f.write("endTime 10;\ndeltaT 0.1;\nwriteInterval 10;\n")
        with open(os.path.join(base, "constant", "radiationProperties"), "w") as f:
            f.write("startDay 15;\nstartTime 15;\nsunTrackingUpdateInterval 300;\n")
        prepara_amanhecer.prepara(base, destino)
        with open(os.path.join(destino, "caso_janelas.json")) as f:
            configurado = json.load(f)
        if (configurado["instante"]["hora_local"] != "05:00:00" or
                configurado["temperatura_ceu_K"] != 293.15):
            raise AssertionError("horario ou temperatura do ceu incorreto")
        resultado = modelo_zona.calcula_dados(configurado)
        if any(abs(t - 293.15) > 1e-6 for t in temperaturas_ar(resultado).values()):
            raise AssertionError("ar das casas nao foi inicializado a 20 C")
        with open(os.path.join(destino, "0", "T")) as f:
            if f.read().count("uniform 293.15;") != 2:
                raise AssertionError("campo CFD nao foi inicializado a 20 C")
        with open(os.path.join(destino, "system", "controlDict")) as f:
            control = f.read()
        if not all(item in control for item in
                   ("endTime 14400;", "deltaT 288;", "writeInterval 1;")):
            raise AssertionError("intervalo ou numero de passos incorreto")
        destino_preservado = os.path.join(pasta, "preservado")
        prepara_amanhecer.prepara(base, destino_preservado,
                                  preserva_estado_inicial=True)
        for nome in ("0/T", "caso_janelas.json"):
            with open(os.path.join(base, nome), "rb") as origem:
                esperado = origem.read()
            with open(os.path.join(destino_preservado, nome), "rb") as saida:
                obtido = saida.read()
            if obtido != esperado:
                raise AssertionError("estado inicial preservado divergiu: " + nome)


def main():
    caso = gera_caso_permanente.calcula()
    testa_amanhecer(caso)
    amostra_solar = copy.deepcopy(caso)
    razoes_300 = forcantes_solares.aplica(amostra_solar, 300.0)
    amostra_solar = copy.deepcopy(caso)
    razoes_600 = forcantes_solares.aplica(amostra_solar, 600.0)
    if not any(abs(razoes_300[o] - razoes_600[o]) > 1e-8
               for o in razoes_300):
        raise AssertionError("ganho solar nas janelas nao varia com o tempo")
    forcantes_solares.aplica(amostra_solar, 300.0)
    forcantes_solares.aplica(amostra_solar, 600.0)
    referencia_solar = copy.deepcopy(caso)
    forcantes_solares.aplica(referencia_solar, 600.0)
    for casa_atual, casa_ref in zip(amostra_solar["casas"],
                                    referencia_solar["casas"]):
        atuais = (casa_atual.get("componentes") or
                  [c for zona in casa_atual["zonas"]
                   for c in zona["componentes"]])
        referencias = (casa_ref.get("componentes") or
                       [c for zona in casa_ref["zonas"]
                        for c in zona["componentes"]])
        if any(a["irradiancia_solar_W_m2"] !=
               b["irradiancia_solar_W_m2"]
               for a, b in zip(atuais, referencias)):
            raise AssertionError("forcante solar depende da chamada anterior")
    inicial = modelo_zona.calcula_dados(caso)
    estado = modelo_zona.extrai_estado_temico(inicial)
    pequeno_ganho = copy.deepcopy(caso)
    pequeno_ganho["casas"][0]["condicoes_zona"]["ganho_interno_convectivo_W"] += 1.0
    pequeno_ganho["casas"][2]["zonas"][0]["condicoes_zona"]["ganho_interno_convectivo_W"] += 1.0
    pequeno = modelo_zona.calcula_dados_transiente(pequeno_ganho, estado, 0.1, 0.1)
    for zona in (("A", None), ("C", "terreo")):
        variacao = temperaturas_ar(pequeno)[zona] - temperaturas_ar(inicial)[zona]
        if not 0.0 < variacao < 1e-6:
            raise AssertionError("passo pequeno perdeu variacao em {}: {}".format(
                zona, variacao))
    quente = copy.deepcopy(caso)
    for casa in quente["casas"]:
        componentes = (casa.get("componentes") or
                       [c for zona in casa["zonas"]
                        for c in zona["componentes"]])
        for componente in componentes:
            componente["temperatura_externa_K"] = 313.15
    estacionario = modelo_zona.calcula_dados(quente)
    anterior = temperaturas_ar(inicial)
    alvo = temperaturas_ar(estacionario)
    primeiro = modelo_zona.calcula_dados_transiente(
        quente, estado, 300.0, 300.0)
    primeiro_t = temperaturas_ar(primeiro)
    for zona, t0 in anterior.items():
        if not t0 < primeiro_t[zona] < alvo[zona]:
            raise AssertionError("capacidade nao reteve memoria em {}".format(zona))
    if max(abs(x) for x in (
            casa["balanco"]["residuo_zona_W"]
            for casa in primeiro["casas"] if "zonas" not in casa)) > 1e-4:
        raise AssertionError("balanco dinamico das casas terreas")
    for casa in primeiro["casas"]:
        if "zonas" in casa:
            if any(abs(z["balanco"]["residuo_zona_W"]) > 1e-4
                   for z in casa["zonas"]):
                raise AssertionError("balanco dinamico das zonas de C")

    estado_seguinte = modelo_zona.extrai_estado_temico(primeiro)
    segundo = modelo_zona.calcula_dados_transiente(
        quente, estado_seguinte, 300.0, 600.0)
    segundo_t = temperaturas_ar(segundo)
    if any(not primeiro_t[zona] < segundo_t[zona] <= alvo[zona]
           for zona in anterior):
        raise AssertionError("estado nao avanca monotonamente no segundo passo")
    print("OK: Euler implicito, memoria termica, cinco zonas e balancos")
    return 0


if __name__ == "__main__":
    sys.exit(main())

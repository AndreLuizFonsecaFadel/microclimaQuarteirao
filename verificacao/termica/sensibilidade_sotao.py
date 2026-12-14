#!/usr/bin/env python3
"""Sensibilidade do sotao a renovacoes de ar (ACH) e a resistencia do forro,
sem CFD: o solver de zonas (termica/modelo_zona.py) com forcante externa
sintetica periodica.

NAO e resultado fisico do caso: a forcante (temperatura do ar, irradiancia,
h externo) e hipotese de conhecimento geral para verao no Sudeste do Brasil.
O que se le daqui e a DIFERENCA entre variantes, nao o valor absoluto. A
variante base (ACH 1/h, forro de R 0,114 m2K/W) e a do caso CAD E4; seu pico
sintetico e comparado com o pico do CFD acoplado (resumo.json do sotao) so como
conferencia de ordem de grandeza do substituto.

Uso: sensibilidade_sotao.py <caso_quadrantes.json> [--casa A] [--saida arq.json]
"""
import argparse
import copy
import json
import math
import os
import sys

RAIZ = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../.."))
sys.path.insert(0, os.path.join(RAIZ, "termica"))
import modelo_zona
import multizona_quadrantes

T_MEDIA_K = 300.15         # 27 C
AMPLITUDE_K = 5.0          # pico as 15 h
G_MAX_W_M2 = 900.0         # horizontal, ceu claro
H_EXTERNO_W_M2K = 12.0     # vento moderado; o CFD E4 usa 0,25 m/s (h ~ 3)
DELTA_CEU_K = 12.0         # T_ceu = T_ar - 12
FATOR_PAREDE = 0.35
FATOR_TELHADO = 0.85
PASSO_S = 600.0
DIAS_DE_PRE_AQUECIMENTO = 3

VARIANTES = [
    ("base ACH 1, forro R 0,114", 1.0, 0.1142857143),
    ("ACH 2", 2.0, 0.1142857143),
    ("ACH 5", 5.0, 0.1142857143),
    ("ACH 10", 10.0, 0.1142857143),
    ("forro R 1,0 (ACH 1)", 1.0, 1.0),
    ("forro R 1,0 + ACH 5", 5.0, 1.0),
    ("forro R 2,5 + ACH 10", 10.0, 2.5),
]


def forcante(tempo_s):
    hora = (tempo_s / 3600.0) % 24.0
    t_ar = T_MEDIA_K + AMPLITUDE_K * math.sin(2.0 * math.pi * (hora - 9.0) / 24.0)
    g = G_MAX_W_M2 * max(0.0, math.sin(math.pi * (hora - 6.0) / 12.0))
    return t_ar, g


def aplica_forcante(casa, tempo_s):
    t_ar, g = forcante(tempo_s)
    for zona in casa["zonas"]:
        for c in zona["componentes"]:
            if c["tipo"] == "piso":
                continue
            fator = FATOR_TELHADO if c["tipo"] == "telhado" else FATOR_PAREDE
            c["temperatura_externa_K"] = t_ar
            c["h_externo_W_m2K"] = H_EXTERNO_W_M2K
            c["irradiancia_solar_W_m2"] = fator * g
            c["temperatura_ceu_K"] = t_ar - DELTA_CEU_K
            c.pop("fluxo_conveccao_externo_para_superficie_W_m2", None)
            c.pop("fluxo_solar_absorvido_externo_W_m2", None)


def variante(casa, ach, r_forro):
    nova = copy.deepcopy(casa)
    for zona in nova["zonas"]:
        if zona["nome"].startswith("sotao"):
            zona["condicoes_zona"]["renovacoes_ar_h"] = ach
    for lig in nova["acoplamentos_interzonais"]:
        if lig["nome"].startswith("forro_"):
            lig["resistencia_condutiva_m2K_W"] = r_forro
    return nova


def estado_de(resultado_casa):
    return modelo_zona.extrai_estado_temico({"casas": [resultado_casa]})["casas"][
        resultado_casa["nome"]]


def roda(casa):
    estado = None
    serie = []
    passos_dia = int(86400 / PASSO_S)
    for k in range(DIAS_DE_PRE_AQUECIMENTO * passos_dia + 1):
        tempo = k * PASSO_S
        aplica_forcante(casa, tempo)
        if estado is None:
            res = multizona_quadrantes.resolve(casa)
        else:
            res = multizona_quadrantes.resolve(casa, estado_anterior=estado,
                                               delta_t_s=PASSO_S)
        if res["residuo_maximo_final_W_m2"] > 1e-3:
            raise ValueError("nao convergiu em t = {:.0f} s".format(tempo))
        estado = estado_de(res)
        if k >= (DIAS_DE_PRE_AQUECIMENTO - 1) * passos_dia:
            serie.append((tempo, {z["nome"]: z["temperatura_ar_interno_K"] - 273.15
                                  for z in res["zonas"]}, forcante(tempo)[0] - 273.15))
    return serie


def resumo(serie, nome_sotao):
    ultimo_dia = serie[-int(86400 / PASSO_S):]
    t_sot = [s[1][nome_sotao] for s in ultimo_dia]
    topo = [max(v for n, v in s[1].items() if n != nome_sotao) for s in ultimo_dia]
    t_ar = [s[2] for s in ultimo_dia]
    return {"sotao_max_C": max(t_sot), "sotao_media_C": sum(t_sot) / len(t_sot),
            "sotao_min_C": min(t_sot),
            "sotao_menos_ar_max_K": max(a - b for a, b in zip(t_sot, t_ar)),
            "pavimento_topo_max_C": max(topo),
            "pavimento_topo_media_C": sum(topo) / len(topo),
            "ar_max_C": max(t_ar)}


def main():
    global H_EXTERNO_W_M2K
    analisador = argparse.ArgumentParser(description=__doc__)
    analisador.add_argument("caso_quadrantes")
    analisador.add_argument("--casa", default="A")
    analisador.add_argument("--saida")
    analisador.add_argument("--h-externo", type=float, default=H_EXTERNO_W_M2K)
    args = analisador.parse_args()
    H_EXTERNO_W_M2K = args.h_externo
    with open(args.caso_quadrantes) as arquivo:
        contrato = json.load(arquivo)
    casa = next(c for c in contrato["casas"] if c["nome"] == args.casa)
    nome_sotao = next(z["nome"] for z in casa["zonas"] if z["nome"].startswith("sotao"))
    saida = {"casa": args.casa, "forcante": {
        "T_media_K": T_MEDIA_K, "amplitude_K": AMPLITUDE_K, "G_max_W_m2": G_MAX_W_M2,
        "h_externo": H_EXTERNO_W_M2K, "delta_ceu_K": DELTA_CEU_K,
        "fator_parede": FATOR_PAREDE, "fator_telhado": FATOR_TELHADO},
        "variantes": []}
    base = None
    print("{:<28}{:>9}{:>9}{:>12}{:>11}".format(
        "variante", "sotao max", "sotao med", "max - ar", "topo max"))
    for nome, ach, r_forro in VARIANTES:
        r = resumo(roda(variante(casa, ach, r_forro)), nome_sotao)
        r.update({"variante": nome, "ach_h": ach, "r_forro_m2K_W": r_forro})
        if base is None:
            base = r
        r["sotao_max_vs_base_K"] = r["sotao_max_C"] - base["sotao_max_C"]
        r["topo_max_vs_base_K"] = r["pavimento_topo_max_C"] - base["pavimento_topo_max_C"]
        saida["variantes"].append(r)
        print("{:<28}{:>9.1f}{:>9.1f}{:>12.1f}{:>11.1f}".format(
            nome, r["sotao_max_C"], r["sotao_media_C"], r["sotao_menos_ar_max_K"],
            r["pavimento_topo_max_C"]))
    if args.saida:
        with open(args.saida, "w") as arquivo:
            json.dump(saida, arquivo, indent=2, sort_keys=True)
            arquivo.write("\n")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Perfil de vento de referencia da Fase 3 a partir de fisica/parametros_fisicos.json.

Python 3.6, so stdlib. Escreve fisica/perfil_referencia.json e imprime o resumo.

Formulas (perfil logaritmico de camada limite neutra, equilibrio):
    u*     = kappa * Uref / ln((Zref + z0) / z0)             (d = 0)
    U(z)   = u* / kappa * ln((z - d + z0) / z0)
    k      = u*^2 / sqrt(Cmu)
    eps(z) = u*^3 / (kappa * (z - d + z0))
    tau/rho no topo = u*^2   (fixedShearStress, como no tutorial atmDownstreamDevelopment)
A forma de u* e a do comentario do tutorial (HW:p. 365); U(z), k e eps sao as
equacoes usuais do perfil de equilibrio e **nao foram conferidas contra o artigo**,
so contra o que o tutorial declara. Conferir antes de usar na Fase 5.

Direcao: meteorologica (de onde vem). O vetor de escoamento (para onde sopra) e
    flowDir = (-sin(theta), -cos(theta), 0)   com x leste e y norte.

Uso: python3 fisica/perfil_vento.py
"""
import json
import math
import os

RAIZ = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
ALTURAS = (1.5, 3.0, 7.35, 8.0, 10.0, 20.0, 40.0)  # 1,5 m = pedestre; 7,35 m = cumeeira do sobrado


def le_parametros():
    with open(os.path.join(RAIZ, "fisica", "parametros_fisicos.json")) as f:
        return {k: v["valor"] for k, v in json.load(f)["parametros"].items()}


def calcula(p):
    kappa, cmu, uref, zref = p["kappa"], p["Cmu"], p["Uref_m_s"], p["Zref_m"]
    z0, d = p["z0_m"], p["d_m"]
    ustar = kappa * uref / math.log((zref - d + z0) / z0)
    th = math.radians(p["direcao_vento_de_graus"])
    perfil = []
    for z in ALTURAS:
        u = ustar / kappa * math.log((z - d + z0) / z0)
        perfil.append({"z_m": z, "U_m_s": round(u, 4), "U_sobre_Uref": round(u / uref, 4),
                       "epsilon_m2_s3": round(ustar ** 3 / (kappa * (z - d + z0)), 6)})
    return {
        "gerado_por": "fisica/perfil_vento.py",
        "entrada": p,
        "ustar_m_s": round(ustar, 5),
        "k_m2_s2": round(ustar ** 2 / math.sqrt(cmu), 5),
        "tensao_topo_sobre_rho_m2_s2": round(ustar ** 2, 6),
        "flowDir": [round(-math.sin(th), 6) + 0.0, round(-math.cos(th), 6) + 0.0, 0.0],
        "perfil": perfil,
    }


def main():
    r = calcula(le_parametros())
    with open(os.path.join(RAIZ, "fisica", "perfil_referencia.json"), "w") as f:
        json.dump(r, f, indent=2, sort_keys=True)
        f.write("\n")
    print("u* = {} m/s   k = {} m2/s2   tau/rho no topo = {} m2/s2   flowDir = {}".format(
        r["ustar_m_s"], r["k_m2_s2"], r["tensao_topo_sobre_rho_m2_s2"], r["flowDir"]))
    print("  z [m]    U [m/s]   U/Uref   epsilon [m2/s3]")
    for q in r["perfil"]:
        print("  {:5.2f}   {:7.3f}   {:6.3f}   {:.5f}".format(
            q["z_m"], q["U_m_s"], q["U_sobre_Uref"], q["epsilon_m2_s3"]))


if __name__ == "__main__":
    main()

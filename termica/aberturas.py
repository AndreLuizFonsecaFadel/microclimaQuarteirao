#!/usr/bin/env python3
"""Lei elementar, opt-in, para fluxo de ar por abertura.

Convencao: vazao positiva vai de ``a`` para ``b``. A lei e de orificio
incompressivel; ela e o nucleo que o futuro adaptador CFD devera alimentar com
a diferenca de pressao entre a zona bem misturada e a face externa. Nao altera
casos sem uma abertura declarada.
"""
from __future__ import division

import math


def vazao_massa_orificio(delta_p_Pa, area_m2, cd, rho_kg_m3):
    """Devolve kg/s; sinal de ``delta_p_Pa`` define a direcao a -> b."""
    if not all(math.isfinite(x) for x in
               (delta_p_Pa, area_m2, cd, rho_kg_m3)):
        raise ValueError("parametro de abertura nao finito")
    if area_m2 <= 0.0 or cd <= 0.0 or cd > 1.0 or rho_kg_m3 <= 0.0:
        raise ValueError("area, Cd ou densidade invalidos")
    if delta_p_Pa == 0.0:
        return 0.0
    sinal = 1.0 if delta_p_Pa > 0.0 else -1.0
    return sinal * cd * area_m2 * math.sqrt(2.0 * rho_kg_m3 * abs(delta_p_Pa))


def potencias_sensiveis(mdot_kg_s, cp_J_kgK, temperatura_a_K,
                         temperatura_b_K):
    """Potencia convectiva conservativa aplicada a a e b, em W.

    Para fluxo a -> b, o ar de a chega em b a ``temperatura_a_K``. A
    aproximacao de volumes bem misturados usa potencias opostas, portanto a
    soma e exatamente zero. O fechamento de massa/pressao fica fora desta lei.
    """
    if not all(math.isfinite(x) for x in
               (mdot_kg_s, cp_J_kgK, temperatura_a_K, temperatura_b_K)):
        raise ValueError("estado de abertura nao finito")
    if cp_J_kgK <= 0.0:
        raise ValueError("cp invalido")
    if mdot_kg_s >= 0.0:
        q_b = mdot_kg_s * cp_J_kgK * (temperatura_a_K - temperatura_b_K)
    else:
        q_b = (-mdot_kg_s) * cp_J_kgK * (temperatura_a_K - temperatura_b_K)
    return -q_b, q_b

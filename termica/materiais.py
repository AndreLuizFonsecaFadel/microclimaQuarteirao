#!/usr/bin/env python3
"""Catalogo de materiais do solo e a camada efetiva que os representa no solver.

O solver de zonas modela cada componente como uma parede de dois nos (face
externa e face interna, capacidade C/2 em cada uma, resistencia R entre elas).
O solo real e semi-infinito: so a camada superior responde ao ciclo diario.
``camada_efetiva`` escolhe (R, C) para que o componente reproduza, na
frequencia diaria, a admitancia de superficie do semi-infinito

    Y = e * sqrt(i * w),   e = sqrt(k * rho*c)   (efusividade),   w = 2 pi / P

com a face interna presa a um reservatorio por h_interno. Sao duas equacoes
(parte real e imaginaria de Y) para duas incognitas (R, C): a solucao e unica
na faixa fisica e da R ~ 0,99 * sqrt(alfa P / pi) / k, C ~ rho*c * R * k.
Isso casa amplitude e fase **da frequencia diaria**; harmonicos e transientes
curtos nao sao casados (ver testa_materiais.py).

Os valores de materiais.json sao hipoteses, nao medicao.
"""
import cmath
import json
import math
import os

AQUI = os.path.dirname(os.path.abspath(__file__))
CATALOGO = os.path.join(AQUI, "materiais.json")
H_INTERNO_RESERVATORIO = 1000.0
CHAVES = ("absortancia_solar", "emissividade", "condutividade_W_mK",
          "capacidade_volumetrica_J_m3K", "fracao_evaporativa_solar", "origem")


def carrega(caminho=CATALOGO):
    with open(caminho) as arquivo:
        dados = json.load(arquivo)
    if dados.get("versao") != "materiais-solo-0.1":
        raise ValueError("versao do catalogo de materiais desconhecida")
    periodo = dados["periodo_s"]
    if not periodo > 0:
        raise ValueError("periodo invalido")
    for nome, mat in dados["materiais"].items():
        if set(mat) != set(CHAVES):
            raise ValueError("material {}: chaves {}".format(nome, sorted(mat)))
        for chave in CHAVES[:-1]:
            if not (isinstance(mat[chave], (int, float)) and
                    (mat[chave] >= 0 if chave == "fracao_evaporativa_solar"
                     else mat[chave] > 0)):
                raise ValueError("material {}: {} invalido".format(nome, chave))
        if mat["absortancia_solar"] > 1 or mat["emissividade"] > 1:
            raise ValueError("material {}: alfa/epsilon acima de 1".format(nome))
        if mat["fracao_evaporativa_solar"] > 1:
            raise ValueError("material {}: fracao evaporativa acima de 1".format(nome))
    return dados


def admitancia_lumped(resistencia, capacidade, h, omega):
    """Admitancia da face externa do componente de dois nos (fisica pura)."""
    c = 0.5 * capacidade
    return 1j * omega * c + 1.0 / (resistencia + 1.0 / (1j * omega * c + h))


def camada_efetiva(condutividade, capacidade_volumetrica, periodo_s=86400.0,
                   h=H_INTERNO_RESERVATORIO):
    """(resistencia m2K/W, capacidade J/m2K) que casam o semi-infinito em P."""
    omega = 2.0 * math.pi / periodo_s
    alvo = math.sqrt(condutividade * capacidade_volumetrica) * cmath.sqrt(1j * omega)

    def resistencia(c):
        return 1.0 / (alvo - 1j * omega * c) - 1.0 / (1j * omega * c + h)

    # A parte imaginaria de R(c) tem um unico zero na faixa fisica
    inf, sup = 1.0, 1.0e8
    if resistencia(inf).imag * resistencia(sup).imag > 0:
        raise ValueError("sem solucao para k={}, rho*c={}".format(
            condutividade, capacidade_volumetrica))
    for _ in range(200):
        meio = math.sqrt(inf * sup)
        if resistencia(inf).imag * resistencia(meio).imag <= 0:
            sup = meio
        else:
            inf = meio
    c = 0.5 * (inf + sup)
    r = resistencia(c).real
    if not (r > 0 and c > 0):
        raise ValueError("camada efetiva nao fisica")
    return r, 2.0 * c


def propriedades(nome, catalogo=None):
    """Material do catalogo mais a camada efetiva calculada."""
    catalogo = catalogo or carrega()
    if nome not in catalogo["materiais"]:
        raise ValueError("material desconhecido: " + nome)
    mat = dict(catalogo["materiais"][nome])
    r, c = camada_efetiva(mat["condutividade_W_mK"],
                          mat["capacidade_volumetrica_J_m3K"],
                          catalogo["periodo_s"])
    mat["resistencia_condutiva_m2K_W"] = r
    mat["capacidade_areal_J_m2K"] = c
    mat["espessura_efetiva_m"] = r * mat["condutividade_W_mK"]
    return mat

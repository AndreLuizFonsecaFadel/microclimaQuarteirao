#!/usr/bin/env python3
"""Aberturas individuais devem preservar a geometria agrupada do piloto."""
from __future__ import print_function

import os
import sys
import tempfile

RAIZ = os.path.normpath(os.path.join(os.path.dirname(__file__), "../.."))
sys.path.insert(0, os.path.join(RAIZ, "geometria"))
sys.path.insert(0, os.path.join(RAIZ, "termica"))
import gera_janelas_piloto as janelas
import gera_quadrantes
import prepara_caso_externo


def main():
    cfg = janelas.configura()
    agrupadas = janelas.janelas(cfg)
    individuais = janelas.janelas(cfg, individuais=True)
    if len(agrupadas) != 20 or len(individuais) != 40:
        raise AssertionError("esperados 20 patches agrupados e 40 individuais")
    for nome, dado in agrupadas.items():
        partes = [individuais[nome + "_1"], individuais[nome + "_2"]]
        if sum(len(x["caixas_m"]) for x in partes) != len(dado["caixas_m"]):
            raise AssertionError("particao de janela falhou: " + nome)
        if any(x["caixas_m"][0] not in dado["caixas_m"] for x in partes):
            raise AssertionError("caixa individual fora da janela: " + nome)
        if janelas.area_geometrica_ideal(dado, cfg) != 4.0:
            raise AssertionError("area agrupada incorreta: " + nome)
        if any(janelas.area_geometrica_ideal(x, cfg) != 2.0 for x in partes):
            raise AssertionError("area individual incorreta: " + nome)
    if gera_quadrantes._patch_componente(
            "C", {"nome": "janela_norte_1"}, "terreo") != \
            "casa_C_janela_norte_terreo_1":
        raise AssertionError("patch individual de C deve preservar piso antes do indice")
    if gera_quadrantes._patch_componente(
            "C", {"nome": "janela_norte"}, "superior") != \
            "casa_C_janela_norte_superior":
        raise AssertionError("patch agrupado de C mudou de formato")
    contrato = {"janelas_reais": True, "casas": [{"nome": "A",
        "componentes": [{"temperatura_ceu_K": 298.15}]}]}
    # A elevacao do dado comum nao deve inventar temperatura; ela so aceita
    # o valor unico ja presente nos componentes do contrato de origem.
    if gera_quadrantes.temperatura_ceu_do_contrato(contrato) != 298.15:
        raise AssertionError("controle da temperatura de ceu de origem falhou")
    if prepara_caso_externo.TEMPERATURA_CEU_PADRAO_K != 298.15:
        raise AssertionError("temperatura de ceu padrao mudou sem revisao")
    with tempfile.TemporaryDirectory() as pasta:
        os.mkdir(os.path.join(pasta, "system"))
        controle = os.path.join(pasta, "system", "controlDict")
        with open(controle, "w") as arquivo:
            arquivo.write("deltaT 1;\nwriteControl timeStep;\nfunctions\n{\n}\n")
        gera_quadrantes.configura_adaptativo(pasta)
        with open(controle) as arquivo:
            texto = arquivo.read()
        for esperado in ("adjustTimeStep yes;", "maxCo 0.95;",
                         "maxDeltaT 0.2;", "writeControl runTime;",
                         "limitePassoQuadrantes", "tempoCfdAdaptativo"):
            if esperado not in texto:
                raise AssertionError("controle adaptativo ausente: " + esperado)
    print("OK: 40 janelas fisicas podem receber patch individual sem remalhar")


if __name__ == "__main__":
    main()

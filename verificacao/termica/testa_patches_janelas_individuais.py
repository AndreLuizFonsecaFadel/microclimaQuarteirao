#!/usr/bin/env python3
"""Aberturas individuais devem preservar a geometria agrupada do piloto."""
from __future__ import print_function

import os
import sys

RAIZ = os.path.normpath(os.path.join(os.path.dirname(__file__), "../.."))
sys.path.insert(0, os.path.join(RAIZ, "geometria"))
import gera_janelas_piloto as janelas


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
    print("OK: 40 janelas fisicas podem receber patch individual sem remalhar")


if __name__ == "__main__":
    main()

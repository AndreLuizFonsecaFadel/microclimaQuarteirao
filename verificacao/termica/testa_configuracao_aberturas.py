#!/usr/bin/env python3
"""Testes do catalogo fechado por padrao de portas e janelas."""
from __future__ import print_function

import json
import os
import sys
import tempfile

RAIZ = os.path.normpath(os.path.join(os.path.dirname(__file__), "../.."))
sys.path.insert(0, os.path.join(RAIZ, "termica"))
import configuracao_aberturas as configuracao


def falha(condicao, texto):
    if not condicao:
        raise AssertionError(texto)


def main():
    base = configuracao.carrega_configuracao()
    falha(len(base) == 60, "E4 deve ter 20 portas e 40 janelas nomeadas")
    falha(not configuracao.ativas(base), "padrao deve manter tudo fechado")
    portas = [x for x in base.values() if x["tipo"] == "porta"]
    janelas = [x for x in base.values() if x["tipo"] == "janela"]
    falha(len(portas) == 20 and len(janelas) == 40, "contagem por tipo")
    falha(base["entidade:a/terreo/janela/norte-1"]["patch_cfd_individual"] ==
          "casa_A_janela_norte_1", "patch individual da janela A")
    falha(base["entidade:c/superior/janela/leste-2"]["patch_cfd_individual"] ==
          "casa_C_janela_leste_superior_2", "patch individual da janela C")
    alvo = "entidade:a/terreo/janela/norte-1"
    arq = tempfile.NamedTemporaryFile(mode="w", delete=False)
    try:
        json.dump({"aberturas": {alvo: {"estado": "aberta", "fracao_aberta": .5}}}, arq)
        arq.close()
        escolhido = configuracao.carrega_configuracao(arq.name)
        falha(len(configuracao.ativas(escolhido)) == 1, "uma abertura ativa")
        falha(configuracao.ativas(escolhido)[0]["area_maxima_m2"] == 2.0,
              "area nominal da janela")
    finally:
        os.unlink(arq.name)
    print("OK: catalogo de 60 aberturas, padrao fechado e sobrescrita valida")


if __name__ == "__main__":
    main()

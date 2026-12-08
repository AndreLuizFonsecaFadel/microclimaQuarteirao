#!/usr/bin/env python3
"""Teste do contrato de identidade, incluindo topologias fora do E4."""
from __future__ import print_function

import identificadores_e4 as ids


def exige(condicao, mensagem):
    if not condicao:
        raise AssertionError(mensagem)


def main():
    exige(ids.zona_id("a", "terreo", "sudoeste") ==
          "zona:a/terreo/sudoeste", "compatibilidade E4")
    porao = ids.zona_id("casa-a", "subsolo-1", "deposito-1")
    corredor = ids.zona_id("casa-a", "terreo-1", "corredor-1")
    sotao = ids.zona_id("predio-17", "sotao-2", "quadrante-12")
    exige(porao == "zona:casa-a/subsolo-1/deposito-1", "porao")
    exige(corredor == "zona:casa-a/terreo-1/corredor-1", "corredor")
    exige(sotao == "zona:predio-17/sotao-2/quadrante-12", "sotao")
    exige(ids.superficie_id("casa-a", "terreo-1", "parede-norte",
                             "corredor-1") ==
          "superficie:casa-a/terreo-1/corredor-1/parede-norte", "superficie")
    exige(ids.ligacao_id("porta-1") == "ligacao:porta-1", "ligacao")
    exige(ids.zona_de_apelido("a", "terreo_q0") == "zona:a/terreo/sudoeste",
          "alias legado")
    try:
        ids.zona_id("Casa A", "terreo", "q0")
    except ValueError:
        pass
    else:
        raise AssertionError("token invalido aceito")
    print("ok")


if __name__ == "__main__":
    main()

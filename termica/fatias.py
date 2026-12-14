#!/usr/bin/env python3
"""Fatia de uma zona: o indice, na casa, que seleciona o peso por face.

A chave do acoplamento por face e (patch, fatia). Uma zona declara a fatia no
contrato (``"fatia": n``); sem declaracao vale o sufixo legado ``_q<n>`` dos
quadrantes das casas do E4. A regra e a mesma do C++ (``mqc::fatiaDaZona``)."""
import re


def fatia_da_zona(zona):
    if "fatia" in zona:
        fatia = zona["fatia"]
        if isinstance(fatia, bool) or not isinstance(fatia, int) or fatia < 0:
            raise ValueError("fatia invalida em {}: {!r}".format(
                zona.get("nome"), fatia))
        return fatia
    achado = re.search(r"_q([0-9]+)$", zona["nome"])
    if achado is None:
        raise ValueError(
            "zona sem fatia declarada nem sufixo _q<n>: " + zona["nome"])
    return int(achado.group(1))


def peso_da_fatia(pesos, fatia):
    """Fatia alem do vetor de pesos da face vale zero."""
    return pesos[fatia] if fatia < len(pesos) else 0.0

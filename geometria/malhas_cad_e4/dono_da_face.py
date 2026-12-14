#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Dono de cada face de superficie externa, lido da topologia do BREP.

A opcao "superficie-zona por construcao": a malha CFD nasce com um patch por
(grupo CAD, zona-dona), de modo que cada face de contorno pertence a uma zona
sem divisao geometrica posterior. O dono sai dos rotulos dos solidos vizinhos
(``faces_vizinhos.json``, emitido por ``gera_cad_e4_salome.py``), nunca de
indice de face, coordenada ou ordem de lista.

Classes:

* ``zona``      -- a face toca uma zona (ou a laje que a separa de outro piso):
                   o dono e uma zona e o patch recebe peso 1 para ela.
* ``cobertura`` -- a face toca o volume de cobertura (empena, telhado, laje de
                   cobertura), que nao e zona: o BREP nao diz a que zona ela
                   pertence e o peso continua por projecao geometrica.

Nome do patch: ``<grupo>__<nome_execucao da zona>`` ou ``<grupo>__cobertura``.
"""
from __future__ import print_function

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import identificadores_e4 as ids

SEPARADOR = "__"
SUFIXO_COBERTURA = "cobertura"


def dono(grupo, vizinhos):
    """Retorna ``("zona", id_zona)`` ou ``("cobertura", None)``."""
    outros = sorted(set(v for v in vizinhos if v != "fluido"))
    if len(outros) != 1:
        raise ValueError("face de {} sem vizinho unico alem do fluido: {}".format(
            grupo, vizinhos))
    rotulo = outros[0]
    tipo, _, resto = rotulo.partition(":")
    if tipo == "zona":
        ids.analisa_id(rotulo)
        return "zona", rotulo
    if tipo == "cobertura":
        return "cobertura", None
    if tipo == "entidade":
        partes = resto.split("/")
        # laje entre pisos: a faixa de parede ao lado dela pertence a zona do
        # piso declarado no grupo, no quadrante da propria laje
        if len(partes) == 4 and partes[2] == "laje":
            return "zona", ids.zona_id(partes[0], grupo.split("_")[-1], partes[3])
    raise ValueError("dono indeterminado em {}: {}".format(grupo, vizinhos))


def nome_patch(grupo, classe, id_zona):
    if classe == "cobertura":
        return grupo + SEPARADOR + SUFIXO_COBERTURA
    return grupo + SEPARADOR + ids.nome_execucao(id_zona)


def zona_do_patch(nome):
    """Inverso de ``nome_patch``: ``(grupo, id_zona | None)`` ou ``None``."""
    if SEPARADOR not in nome:
        return None
    grupo, _, sufixo = nome.partition(SEPARADOR)
    if sufixo == SUFIXO_COBERTURA:
        return grupo, None
    return grupo, ids.zona_de_nome_execucao(sufixo)

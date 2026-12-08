#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Padrao canonico de identificadores semanticos multizona.

Esta e a fonte unica para nomes que atravessam geometria, CAD, contrato
termico, pos-processamento e relatorios. IDs canonicos usam minusculas,
separador ``/`` e nunca codificam a ordem de listas, faces ou celulas.

    edificio:a
    apartamento:a/principal
    piso:a/terreo
    zona:a/terreo/sudoeste
    zona:predio-17/sotao-2/corredor-1
    entidade:a/terreo/parede-interna/sul

O OpenFOAM conserva seus nomes de patch, por compatibilidade:
``casa_A_parede_sul``. Ja ``terreo_q0`` e um apelido de execucao legado;
na fronteira de entrada/saida deve ser convertido para o ID de zona acima.

O E4 e uma instancia do contrato, nao seu limite: ``piso`` aceita qualquer
nivel declarado (por exemplo ``subsolo-1`` ou ``sotao-2``), e ``zona`` aceita
corredor, deposito e outros papeis alem dos quatro quadrantes E4. A ordem de
listas, coordenadas, malhas, patches e rotulos humanos nunca compoe um ID.
"""
from __future__ import print_function

import re


QUADRANTES = ("sudoeste", "noroeste", "sudeste", "nordeste")
APELIDO_POR_QUADRANTE = dict((nome, "q{}".format(indice))
                             for indice, nome in enumerate(QUADRANTES))
QUADRANTE_POR_APELIDO = dict((apelido, nome)
                             for nome, apelido in APELIDO_POR_QUADRANTE.items())
_TOKEN = re.compile(r"^[a-z][a-z0-9-]*$")


def token(valor, campo):
    """Token local estavel: ASCII minusculo, digitos e hifens internos."""
    if not isinstance(valor, str) or not _TOKEN.match(valor):
        raise ValueError(campo + " invalido: " + repr(valor))
    return valor


def casa(codigo):
    """Codigo interno de casa em minusculas, sem presumir A--D."""
    return token(str(codigo).lower(), "codigo de casa")


def piso(nome):
    """Nivel declarado; o nome historico preserva consumidores do E4."""
    return token(nome, "piso")


def quadrante(nome):
    if nome not in QUADRANTES:
        raise ValueError("quadrante invalido: " + repr(nome))
    return nome


def edificio_id(codigo):
    return "edificio:" + casa(codigo)


def apartamento_id(codigo, nome="principal"):
    return "apartamento:{}/{}".format(casa(codigo), token(nome, "apartamento"))


def piso_id(codigo, nome):
    return "piso:{}/{}".format(casa(codigo), piso(nome))


def zona_id(codigo, nome_piso, nome_zona):
    """ID de zona, sem presumir quadrantes nem quantidade de niveis."""
    return "zona:{}/{}/{}".format(casa(codigo), piso(nome_piso),
                                    token(nome_zona, "zona"))


def zona_de_apelido(codigo, apelido):
    """Converte ``terreo_q0`` para o ID semantico correspondente."""
    partes = apelido.rsplit("_", 1)
    if len(partes) != 2 or partes[1] not in QUADRANTE_POR_APELIDO:
        raise ValueError("apelido de zona invalido: " + repr(apelido))
    return zona_id(codigo, partes[0], QUADRANTE_POR_APELIDO[partes[1]])


def rotulo_zona(identificador):
    """Rotulo humano curto, sem perder o ID canonico nos dados."""
    partes = identificador.split(":", 1)
    if len(partes) != 2 or partes[0] != "zona":
        raise ValueError("id de zona invalido: " + repr(identificador))
    itens = partes[1].split("/")
    if len(itens) != 3 or zona_id(itens[0], itens[1], itens[2]) != identificador:
        raise ValueError("id de zona invalido: " + repr(identificador))
    return "{}/{}".format(itens[1], itens[2])


def entidade_id(codigo, nome_piso, tipo, nome):
    return "entidade:{}/{}/{}/{}".format(casa(codigo), piso(nome_piso),
                                           token(tipo, "tipo de entidade"),
                                           token(nome, "entidade"))


def superficie_id(codigo, nome_piso, nome_superficie, nome_zona=None):
    """ID de superficie; a zona so entra quando houver dono unico."""
    partes = ["superficie:" + casa(codigo), piso(nome_piso)]
    if nome_zona is not None:
        partes.append(token(nome_zona, "zona"))
    partes.append(token(nome_superficie, "superficie"))
    return "/".join(partes)


def ligacao_id(nome):
    """ID de ligacao; origem e destino ficam em campos explicitos."""
    return "ligacao:" + token(nome, "ligacao")

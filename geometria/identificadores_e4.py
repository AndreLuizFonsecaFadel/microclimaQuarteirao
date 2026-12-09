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

Gramatica completa (``analisa_id`` e ``valida_id`` a aplicam)::

    edificio:<ed>                         predio ou casa
    apartamento:<ed>/<apt>                unidade; CONTEINER, nao entra no ID
    piso:<ed>/<piso>                      nivel: porao, terreo, andar-2, sotao
    zona:<ed>/<piso>/<zona>               ambiente: sala, corredor-1, deposito
    entidade:<ed>/<piso>/<tipo>/<nome>    parede, porta, laje, escada, janela
    entidade:dominio/<nome>               contexto externo (rua, terreno)
    superficie:<ed>/<piso>[/<zona>]/<nome>
    ligacao:<nome>

Regras que tornam o padrao aplicavel a qualquer composicao:

* ``<piso>`` e unico no edificio e ``<zona>`` e unica no piso. O apartamento
  e conteiner (campo ``apartamento_id``) e nao compoe o ID, para que andar
  comum, corredor de uso comum e duplex tenham um unico ID cada. Dois
  apartamentos no mesmo nivel diferenciam-se no proprio token
  (``esquerdo-terreo``, ``apt-101-sala``).
* ``dominio`` e reservado: nao e codigo de edificio.
* Rotulo humano ("Terreo", "1o andar", "Sotao") entra por ``normaliza_rotulo``,
  que e deterministica; colisao entre rotulos e erro, nunca sufixo silencioso.
* Nome de execucao (patch, campo, arquivo) vem de ``nome_execucao`` e volta
  por ``zona_de_apelido``; ``terreo_qN`` continua aceito so como legado E4.
"""
from __future__ import print_function

import re
import unicodedata


QUADRANTES = ("sudoeste", "noroeste", "sudeste", "nordeste")
APELIDO_POR_QUADRANTE = dict((nome, "q{}".format(indice))
                             for indice, nome in enumerate(QUADRANTES))
QUADRANTE_POR_APELIDO = dict((apelido, nome)
                             for nome, apelido in APELIDO_POR_QUADRANTE.items())
_TOKEN = re.compile(r"^[a-z][a-z0-9-]*$")
RESERVADO_DOMINIO = "dominio"
SEPARADOR_EXECUCAO = "__"
PREFIXO_ZONA_EXECUCAO = "zona" + SEPARADOR_EXECUCAO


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
    """Converte um nome de execucao para o ID semantico correspondente.

    Aceita o nome gerado por ``nome_execucao`` (qualquer composicao) e o
    apelido legado ``<piso>_qN`` do E4.
    """
    if apelido.startswith(PREFIXO_ZONA_EXECUCAO):
        identificador = zona_de_nome_execucao(apelido)
        if identificador.split(":", 1)[1].split("/")[0] != casa(codigo):
            raise ValueError("apelido de outra casa: " + repr(apelido))
        return identificador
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


def normaliza_rotulo(texto):
    """Rotulo humano -> token. ``Terreo``->``terreo``, ``1o andar``->``n1-andar``.

    Passos: remove indicador ordinal, acentos, caixa; tudo que nao e
    letra ou digito vira hifen; token iniciado por digito ganha o prefixo
    ``n``. Rotulo sem letra nem digito e erro.
    """
    if not isinstance(texto, str):
        raise ValueError("rotulo invalido: " + repr(texto))
    for marca in ("\u00ba", "\u00aa", "\u00b0"):
        texto = texto.replace(marca, "")
    sem_acento = "".join(c for c in unicodedata.normalize("NFKD", texto)
                         if not unicodedata.combining(c))
    limpo = re.sub(r"[^a-z0-9]+", "-", sem_acento.lower()).strip("-")
    if not limpo:
        raise ValueError("rotulo sem conteudo: " + repr(texto))
    if limpo[0].isdigit():
        limpo = "n" + limpo
    return token(limpo, "rotulo")


def normaliza_rotulos(rotulos):
    """Mapa rotulo -> token; colisao entre rotulos distintos e erro."""
    mapa, donos = {}, {}
    for rotulo in rotulos:
        valor = normaliza_rotulo(rotulo)
        if donos.setdefault(valor, rotulo) != rotulo:
            raise ValueError("rotulos {!r} e {!r} colidem em {!r}".format(
                donos[valor], rotulo, valor))
        mapa[rotulo] = valor
    return mapa


def nome_execucao(identificador):
    """ID de zona -> nome seguro para patch, campo e arquivo.

    Os tokens nao contem ``_``, logo ``__`` separa sem ambiguidade e a
    conversao inversa e exata. Nao depende de quadrantes nem de pisos fixos.
    """
    analise = analisa_id(identificador)
    if analise["categoria"] != "zona":
        raise ValueError("so zona tem nome de execucao: " + repr(identificador))
    return SEPARADOR_EXECUCAO.join(
        ["zona", analise["edificio"], analise["piso"], analise["zona"]])


def zona_de_nome_execucao(nome):
    partes = nome.split(SEPARADOR_EXECUCAO)
    if len(partes) != 4 or partes[0] != "zona":
        raise ValueError("nome de execucao invalido: " + repr(nome))
    return zona_id(partes[1], partes[2], partes[3])


_CATEGORIAS = {
    "edificio": ("edificio",),
    "apartamento": ("edificio", "apartamento"),
    "piso": ("edificio", "piso"),
    "zona": ("edificio", "piso", "zona"),
    "ligacao": ("nome",),
}


def analisa_id(identificador):
    """Decompoe e valida um ID; ``ValueError`` se fugir da gramatica."""
    if not isinstance(identificador, str) or ":" not in identificador:
        raise ValueError("id invalido: " + repr(identificador))
    categoria, resto = identificador.split(":", 1)
    itens = resto.split("/")
    if categoria in _CATEGORIAS:
        campos = _CATEGORIAS[categoria]
    elif categoria == "entidade":
        campos = (("edificio", "nome") if itens[0] == RESERVADO_DOMINIO
                  else ("edificio", "piso", "tipo", "nome"))
    elif categoria == "superficie":
        campos = {3: ("edificio", "piso", "nome"),
                  4: ("edificio", "piso", "zona", "nome")}.get(len(itens))
    else:
        campos = None
    if campos is None or len(itens) != len(campos):
        raise ValueError("id fora da gramatica: " + repr(identificador))
    analise = {"categoria": categoria}
    for campo, valor in zip(campos, itens):
        if campo == "edificio" and categoria != "entidade":
            token(valor, "edificio")
        elif campo != "edificio" or valor != RESERVADO_DOMINIO:
            token(valor, campo)
        analise[campo] = valor
    if (analise.get("edificio") == RESERVADO_DOMINIO
            and categoria != "entidade"):
        raise ValueError("'dominio' e reservado: " + repr(identificador))
    return analise


def valida_id(identificador, categoria):
    """Confere que o ID e da categoria esperada e esta na gramatica."""
    if analisa_id(identificador)["categoria"] != categoria:
        raise ValueError("esperado {}: {!r}".format(categoria, identificador))
    return identificador

#!/usr/bin/env python3
"""Prepara um caso C++ ja concluido para continuar ate um novo endTime.

No proprio caso:
  - exige termica_concluida.json e termica_estado.json no mesmo tempo, que
    tem de ser multiplo de writeInterval (o writeControl runTime conta a
    partir do startTime da retomada);
  - ajusta startFrom latestTime, endTime e maxDeltaT. O teto do limitador de
    passo e tetoInicial * fator^(ceil(fim/periodo) - 1), igual ao que
    roda_termico_adaptativo.py exige;
  - move termica_concluida.json para termica_concluida_ate_<t>.json.

Uso: prepara_retomada_cpp.py CASO --ate SEGUNDOS
Depois: bash execucao/submete_termico_adaptativo.sh --retomar --tempo D-HH:MM:SS CASO
"""
import argparse
import json
import math
import os
import re
import sys


def entrada(texto, chave):
    achado = re.search(r"(?m)^\s*%s\s+([^;\s]+)\s*;" % chave, texto)
    if not achado:
        raise ValueError("controlDict sem " + chave)
    return achado.group(1)


def troca(texto, chave, valor):
    novo, n = re.subn(r"(?m)^(\s*%s\s+)[^;]+;" % chave, r"\g<1>%s;" % valor, texto, 1)
    if n != 1:
        raise ValueError("controlDict sem " + chave)
    return novo


def prepara(caso, ate):
    if not os.path.isfile(os.path.join(caso, "constant", "zonasTermicas.contrato")):
        raise ValueError("caso nao esta convertido para o acoplamento C++")
    with open(os.path.join(caso, "termica_concluida.json")) as arquivo:
        concluida = json.load(arquivo)
    with open(os.path.join(caso, "termica_estado.json")) as arquivo:
        estado = json.load(arquivo)
    tempo = estado["tempo_s"]
    if not math.isclose(concluida["tempo_s"], tempo, abs_tol=1e-3):
        raise ValueError("termica_concluida e termica_estado divergem")
    if ate <= tempo:
        raise ValueError("--ate tem de passar de t = %s s" % tempo)
    caminho = os.path.join(caso, "system", "controlDict")
    with open(caminho) as arquivo:
        texto = arquivo.read()
    escrita = float(entrada(texto.split("functions", 1)[0], "writeInterval"))
    razao = tempo / escrita
    if abs(razao - round(razao)) > 1e-6:
        raise ValueError("t = %s s nao e multiplo de writeInterval = %s" % (tempo, escrita))
    bloco = re.search(r"limitePassoQuadrantes\s*\{([^{}]*)\}", texto)
    if not bloco:
        raise ValueError("limitador de passo ausente")
    teto = float(entrada(bloco.group(1), "tetoInicial"))
    periodo = float(entrada(bloco.group(1), "periodo"))
    fator = float(entrada(bloco.group(1), "fator"))
    maximo = teto * fator ** (math.ceil(ate / periodo) - 1)
    texto = troca(texto, "startFrom", "latestTime")
    texto = troca(texto, "endTime", str(int(ate)) if ate == int(ate) else repr(ate))
    texto = troca(texto, "maxDeltaT", repr(maximo))
    with open(caminho, "w") as arquivo:
        arquivo.write(texto)
    os.rename(os.path.join(caso, "termica_concluida.json"),
              os.path.join(caso, "termica_concluida_ate_%d.json" % round(tempo)))
    print("retomada preparada: t = %s s -> %s s, maxDeltaT = %r" % (tempo, ate, maximo))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("caso")
    parser.add_argument("--ate", type=float, required=True)
    args = parser.parse_args()
    try:
        prepara(os.path.abspath(args.caso), args.ate)
    except (OSError, ValueError, KeyError) as erro:
        print("ERRO: {}".format(erro), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Converte um caso preparado pelo Python para o acoplamento em C++.

Parte de um destino ja preparado por execucao/prepara_quadrantes_adaptativo.py
(ainda nao rodado) e, no proprio destino:
  - troca o functionObject externalCoupled `acoplamentoCasas` pelo
    `zonasTermicas` (libmicroclimaZonas), na mesma posicao da lista, e remove
    o `tempoCfdAdaptativo`, que so servia ao supervisor Python;
  - escreve constant/zonasTermicas.contrato a partir do caso_quadrantes.json.
O caso deixa de precisar do supervisor Python e da pasta comms.

Uso: converte_caso_para_cpp.py CASO
"""
import os
import re
import subprocess
import sys

RAIZ = os.path.normpath(os.path.join(os.path.dirname(__file__), "../.."))

BLOCO = """    zonasTermicas
    {
        type            zonasTermicas;
        libs            ( libmicroclimaZonas );
        contrato        "constant/zonasTermicas.contrato";
        calcFrequency   1;
        executeControl  timeStep;
        writeControl    writeTime;
        log             true;
    }
"""


def acha_bloco(texto, nome):
    """Intervalo [inicio, fim) do bloco `nome { ... }`, com chaves balanceadas."""
    achados = list(re.finditer(r"(?m)^[ \t]*%s\s*\n?[ \t]*\{" % re.escape(nome),
                               texto))
    if len(achados) != 1:
        raise ValueError("bloco %s ausente ou ambiguo (%d)" % (nome, len(achados)))
    inicio = achados[0].start()
    profundidade = 0
    for i in range(achados[0].end() - 1, len(texto)):
        if texto[i] == "{":
            profundidade += 1
        elif texto[i] == "}":
            profundidade -= 1
            if profundidade == 0:
                fim = i + 1
                if texto[fim:fim + 1] == "\n":
                    fim += 1
                return inicio, fim
    raise ValueError("bloco %s sem fechamento" % nome)


def converte(caso):
    caso = os.path.abspath(caso)
    for processador in os.listdir(caso):
        if processador.startswith("processor"):
            raise ValueError("caso ja decomposto: " + processador)
    controle = os.path.join(caso, "system", "controlDict")
    with open(controle) as arquivo:
        texto = arquivo.read()
    if "zonasTermicas" in texto:
        raise ValueError("caso ja convertido")
    inicio, fim = acha_bloco(texto, "acoplamentoCasas")
    texto = texto[:inicio] + BLOCO + texto[fim:]
    # grava comms/tempo_cfd a cada passo so para o supervisor Python
    inicio, fim = acha_bloco(texto, "tempoCfdAdaptativo")
    texto = texto[:inicio] + texto[fim:]
    with open(controle, "w") as arquivo:
        arquivo.write(texto)
    subprocess.check_call([
        sys.executable,
        os.path.join(RAIZ, "verificacao", "termica", "gera_contrato_cpp.py"),
        caso])
    print("Caso convertido: %s" % caso)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    converte(sys.argv[1])

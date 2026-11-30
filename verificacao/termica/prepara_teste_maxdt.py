#!/usr/bin/env python3
"""Prepara caso de teste curto de atualizacao temporal de maxDeltaT."""
import argparse
import os
import re


def prepara(caso):
    sistema = os.path.join(os.path.abspath(caso), "system")
    control = os.path.join(sistema, "controlDict")
    pasta = os.path.join(sistema, "testeMaxDeltaT")
    if os.path.exists(pasta):
        raise ValueError("estagios ja existem: " + pasta)
    with open(control) as f:
        texto = f.read()
    if len(re.findall(r"(?m)^\s*maxDeltaT\s+0\.2\s*;", texto)) != 1:
        raise ValueError("teste requer maxDeltaT inicial 0.2")
    if texto.count("functions\n{") != 1:
        raise ValueError("secao functions ausente ou ambigua")
    caminhos = [os.path.join(pasta, "controlDict_{}".format(i)) for i in range(4)]
    pares = "\n".join('            ({} "{}")'.format(t, caminho)
                      for t, caminho in zip((-1, 2, 4, 6), caminhos))
    funcao = """
    testeMaxDeltaT
    {{
        type timeActivatedFileUpdate;
        libs (utilityFunctionObjects);
        fileToUpdate "{control}";
        timeVsFile
        (
{pares}
        );
        executeControl timeStep;
        executeInterval 1;
    }}
""".format(control=control, pares=pares)
    texto = texto.replace("functions\n{", "functions\n{" + funcao, 1)
    os.makedirs(pasta)
    for i, caminho in enumerate(caminhos):
        etapa = re.sub(r"(?m)^(\s*maxDeltaT\s+)0\.2\s*;",
                       r"\g<1>{:.15g};".format(0.2 * (1.1 ** i)), texto)
        with open(caminho, "x") as f:
            f.write(etapa)
    with open(control, "w") as f:
        f.write(texto)
    print("Preparados aumentos em 2, 4 e 6 s simulados.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("caso")
    args = parser.parse_args()
    prepara(args.caso)


if __name__ == "__main__":
    main()

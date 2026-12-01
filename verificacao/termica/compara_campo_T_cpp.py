#!/usr/bin/env python3
"""Compara o campo T de dois casos reconstruidos, por patch, em um tempo.

Serve para medir quanto o CFD diverge entre duas rodadas (C++ x Python, ou duas
rodadas C++). Divergencia grande so em contornos abertos e no interior, com
os patches casa_* proximos do ruido de entrada, indica amplificacao de uma
perturbacao pequena pela turbulencia; divergencia nos casa_* indicaria erro no
acoplamento.

Uso: compara_campo_T_cpp.py CASO_A CASO_B TEMPO [--top N]
"""
import argparse
import os
import re

NUM = r"nonuniform List<scalar>\s*\n?(\d+)\s*\n?\(([^)]*)\)"


def le(caminho):
    with open(caminho) as arquivo:
        texto = arquivo.read()
    i = texto.index("boundaryField")
    m = re.search(r"internalField\s+" + NUM, texto[:i])
    campos = [("internal", [float(x) for x in m.group(2).split()])]
    for m in re.finditer(r"\n    (\w+)\n    \{(.*?)\n    \}", texto[i:], re.S):
        v = re.search(r"\n\s*value\s+" + NUM, m.group(2))
        if v:
            campos.append((m.group(1), [float(x) for x in v.group(2).split()]))
    return campos


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("caso_a")
    parser.add_argument("caso_b")
    parser.add_argument("tempo")
    parser.add_argument("--top", type=int, default=4)
    args = parser.parse_args()
    a = le(os.path.join(args.caso_a, args.tempo, "T"))
    b = le(os.path.join(args.caso_b, args.tempo, "T"))
    if [(n, len(x)) for n, x in a] != [(n, len(x)) for n, x in b]:
        raise SystemExit("patches ou tamanhos diferentes")
    dif = sorted(((max(abs(p - q) for p, q in zip(x, y)), n)
                  for (n, x), (_, y) in zip(a, b)), reverse=True)
    casas = [d for d, n in dif if n.startswith("casa_")]
    print("t=%s  maiores: %s" % (args.tempo, ", ".join(
        "%s %.2g K" % (n, d) for d, n in dif[:args.top])))
    print("  interno %.3g K   casa_* (%d patches) max %.3g K" % (
        [d for d, n in dif if n == "internal"][0], len(casas), max(casas)))


if __name__ == "__main__":
    main()

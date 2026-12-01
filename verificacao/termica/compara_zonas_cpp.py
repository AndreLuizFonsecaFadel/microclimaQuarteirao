#!/usr/bin/env python3
"""Compara as temperaturas de zona do functionObject C++ com as do Python.

Os dois lados gravam <caso>/termica_trocas/troca_NNNN.json (casas -> zonas ->
temperatura_ar_interno_K).

As trocas casam pelo indice. Sai com 1 se o tempo, o delta ou alguma
temperatura divergir mais que a tolerancia, se faltar troca de um lado ou se
a estrutura do JSON (chaves, nomes de casas, zonas e superficies) diferir.

Uso: compara_zonas_cpp.py CASO_CPP CASO_PY [--tol-K 1e-6]
"""
import argparse
import glob
import json
import os
import sys


def esqueleto(no):
    """Estrutura do JSON sem os valores numericos."""
    if isinstance(no, dict):
        return {k: esqueleto(v) for k, v in no.items()}
    if isinstance(no, list):
        return [esqueleto(v) for v in no]
    if isinstance(no, (int, float)) and not isinstance(no, bool):
        return 0
    return no


def le_trocas(caso):
    trocas = {}
    for caminho in sorted(glob.glob(os.path.join(caso, "termica_trocas",
                                                 "troca_*.json"))):
        with open(caminho) as arquivo:
            d = json.load(arquivo)
        zonas = {}
        for casa in d["casas"]:
            for zona in casa["zonas"]:
                zonas[(casa["nome"], zona["nome"])] = zona["temperatura_ar_interno_K"]
        trocas[d["indice_troca"]] = {
            "tempo": d["tempo_transiente_s"], "delta": d["delta_t_s"],
            "zonas": zonas, "esqueleto": esqueleto(d)}
    return trocas


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("caso_cpp")
    parser.add_argument("caso_py")
    parser.add_argument("--tol-K", type=float, default=1e-6)
    args = parser.parse_args()
    cpp, py = le_trocas(args.caso_cpp), le_trocas(args.caso_py)
    ruim = []
    if set(cpp) != set(py):
        ruim.append("trocas diferentes: so C++ %s, so Python %s" % (
            sorted(set(cpp) - set(py))[:5], sorted(set(py) - set(cpp))[:5]))
    max_t = max_tempo = max_delta = 0.0
    pior = None
    for indice in sorted(set(cpp) & set(py)):
        a, b = cpp[indice], py[indice]
        if a["esqueleto"] != b["esqueleto"]:
            ruim.append("troca %d: estrutura do JSON diferente" % indice)
        max_tempo = max(max_tempo, abs(a["tempo"] - b["tempo"]))
        max_delta = max(max_delta, abs(a["delta"] - b["delta"]))
        if set(a["zonas"]) != set(b["zonas"]):
            ruim.append("troca %d: zonas diferentes" % indice)
            continue
        for chave, valor in a["zonas"].items():
            d = abs(valor - b["zonas"][chave])
            if d > max_t:
                max_t, pior = d, (indice, chave)
    print("trocas: C++ %d, Python %d, em comum %d" % (
        len(cpp), len(py), len(set(cpp) & set(py))))
    print("max |dt| tempo %.3g s, delta %.3g s" % (max_tempo, max_delta))
    print("max |dT| zona %.3g K%s" % (
        max_t, "" if pior is None else " (troca %d, %s/%s)" % (pior[0], *pior[1])))
    if max_t > args.tol_K:
        ruim.append("dT %.3g K acima de %.3g K" % (max_t, args.tol_K))
    if max_tempo > 1e-8 or max_delta > 1e-8:
        ruim.append("tempo ou delta divergem")
    for r in ruim:
        print("FALHA:", r)
    sys.exit(1 if ruim else 0)


if __name__ == "__main__":
    main()

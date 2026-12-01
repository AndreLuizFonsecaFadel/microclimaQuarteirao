#!/usr/bin/env python3
"""Compara temperaturas de zona de dois casos em instantes fixos.

Para rodadas cujo passo de tempo adaptativo diverge, o indice da troca nao
casa. Aqui cada caso e amostrado em t = k*INTERVALO (busca binaria por indice
em termica_trocas/troca_NNNN.json e interpolacao linear entre as duas trocas
que cercam o instante), e as zonas sao comparadas nesses instantes.

Uso: compara_zonas_por_tempo.py CASO_A CASO_B [--intervalo 288] [--fim 86400]
"""
import argparse
import glob
import json
import os
import sys


def le(caso, indice):
    with open(os.path.join(caso, "termica_trocas", "troca_%04d.json" % indice)) as arquivo:
        d = json.load(arquivo)
    zonas = {}
    for casa in d["casas"]:
        for zona in casa["zonas"]:
            zonas[(casa["nome"], zona["nome"])] = zona["temperatura_ar_interno_K"]
    return d["tempo_transiente_s"], zonas


class Serie(object):
    def __init__(self, caso):
        self.caso = caso
        self.cache = {}
        self.n = len(glob.glob(os.path.join(caso, "termica_trocas", "troca_*.json")))

    def troca(self, indice):
        if indice not in self.cache:
            self.cache[indice] = le(self.caso, indice)
        return self.cache[indice]

    def em(self, tempo):
        """Zonas interpoladas em `tempo`."""
        baixo, alto = 1, self.n
        while alto - baixo > 1:
            meio = (baixo + alto) // 2
            if self.troca(meio)[0] <= tempo:
                baixo = meio
            else:
                alto = meio
        t0, z0 = self.troca(baixo)
        t1, z1 = self.troca(alto)
        if t1 <= t0 or tempo <= t0:
            return z0
        w = min(1.0, (tempo - t0) / (t1 - t0))
        return dict((k, z0[k] + w * (z1[k] - z0[k])) for k in z0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("caso_a")
    parser.add_argument("caso_b")
    parser.add_argument("--intervalo", type=float, default=288.0)
    parser.add_argument("--fim", type=float, default=86400.0)
    args = parser.parse_args()
    a, b = Serie(args.caso_a), Serie(args.caso_b)
    maximo, soma, n = 0.0, 0.0, 0
    pior = None
    por_zona = {}
    k = 1
    while k * args.intervalo <= args.fim + 1e-9:
        t = k * args.intervalo
        za, zb = a.em(t), b.em(t)
        if set(za) != set(zb):
            print("FALHA: zonas diferentes em t = %s" % t)
            return 1
        for chave in za:
            d = abs(za[chave] - zb[chave])
            soma += d
            n += 1
            por_zona[chave] = max(por_zona.get(chave, 0.0), d)
            if d > maximo:
                maximo, pior = d, (t, chave)
        k += 1
    print("instantes: %d, zonas: %d" % (k - 1, len(por_zona)))
    print("max |dT| = %.3e K em t = %s s (%s/%s)" % (maximo, pior[0], pior[1][0], pior[1][1]))
    print("media |dT| = %.3e K" % (soma / n))
    return 0


if __name__ == "__main__":
    sys.exit(main())

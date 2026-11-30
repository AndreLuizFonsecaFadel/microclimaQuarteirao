#!/usr/bin/env python3
"""Comunicacao de tempo para ensaio MPI de passo adaptativo."""
import math


def le_passo(caminho, indice_anterior, tempo_anterior):
    with open(caminho) as arquivo:
        valores = arquivo.read().split()
    if len(valores) != 3:
        raise ValueError("registro de tempo CFD incompleto")
    indice = int(valores[0])
    tempo, delta = map(float, valores[1:])
    if (indice != indice_anterior + 1 or not math.isfinite(tempo) or
            not math.isfinite(delta) or delta <= 0 or tempo <= tempo_anterior or
            not math.isclose(tempo - tempo_anterior, delta,
                             rel_tol=1e-8, abs_tol=1e-10)):
        raise ValueError("tempo CFD inconsistente ou fora de sequencia")
    return indice, tempo, delta

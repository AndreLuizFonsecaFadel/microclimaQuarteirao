#!/usr/bin/env python3
"""Verifica particionamento de area de faces sobre cortes dos quadrantes."""
import os
import sys

RAIZ = os.path.normpath(os.path.join(os.path.dirname(__file__), "../.."))
sys.path.insert(0, os.path.join(RAIZ, "geometria"))
import quadrantes_superficie as quad


def main():
    casos = [
        ([(0, 0, 0), (2, 0, 0), (2, 2, 0), (0, 2, 0)], (1, 1),
         [0.25, 0.25, 0.25, 0.25]),
        ([(0, 0, 0), (2, 0, 0), (2, 0, 2), (0, 0, 2)], (0.5, 1),
         [0.25, 0, 0.75, 0]),
        ([(0, 0, 0), (2, 0, 2), (2, 2, 2), (0, 2, 0)], (1, 1),
         [0.25, 0.25, 0.25, 0.25]),
        ([(0, 0, 0), (2, 0, 0), (2, 1, 0), (1, 1, 0),
          (1, 2, 0), (0, 2, 0)], (1, 1),
         [1.0 / 3, 1.0 / 3, 1.0 / 3, 0])]
    for vertices, centro, esperado in casos:
        calculado = quad.fracoes(vertices, *centro)
        if any(abs(a - b) > 1e-10 for a, b in zip(calculado, esperado)):
            raise AssertionError((calculado, esperado))
    try:
        quad.fracoes([(1, 0, 0), (1, 2, 0), (1, 0, 2)], 1, 1)
    except ValueError:
        pass
    else:
        raise AssertionError("face coincidente com corte deve ser tratada explicitamente")
    print("OK: recorte de faces em quadrantes")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Testes sem dependencia externa da lei opt-in de aberturas."""
from __future__ import print_function

import os
import sys
import unittest

RAIZ = os.path.normpath(os.path.join(os.path.dirname(__file__), "../.."))
sys.path.insert(0, os.path.join(RAIZ, "termica"))
import aberturas


class AberturasTest(unittest.TestCase):
    def test_sem_pressao_sem_vazao(self):
        self.assertEqual(0.0, aberturas.vazao_massa_orificio(0, 1, .6, 1.2))

    def test_inverte_sinal_com_pressao(self):
        ida = aberturas.vazao_massa_orificio(9, 2, .6, 1.2)
        volta = aberturas.vazao_massa_orificio(-9, 2, .6, 1.2)
        self.assertAlmostEqual(ida, -volta)

    def test_potencia_conservativa(self):
        qa, qb = aberturas.potencias_sensiveis(.1, 1000, 303.15, 293.15)
        self.assertAlmostEqual(qa + qb, 0.0)
        self.assertAlmostEqual(qb, 1000.0)

    def test_fluxo_invertido_aquece_a(self):
        qa, qb = aberturas.potencias_sensiveis(-.1, 1000, 303.15, 293.15)
        self.assertLess(qa, 0.0)
        self.assertGreater(qb, 0.0)

    def test_rejeita_parametros_invalidos(self):
        with self.assertRaises(ValueError):
            aberturas.vazao_massa_orificio(1, 0, .6, 1.2)
        with self.assertRaises(ValueError):
            aberturas.vazao_massa_orificio(1, 1, 1.1, 1.2)


if __name__ == "__main__":
    unittest.main()

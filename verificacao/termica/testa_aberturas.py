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

    def test_rede_duas_janelas_fecha_massa(self):
        rede = aberturas.resolve_rede_pressao(
            ["sala"],
            [{"nome": "leste", "zona": "sala", "pressao_externa_Pa": 4.0,
              "area_m2": 1.0, "cd": .6, "rho_kg_m3": 1.2},
             {"nome": "oeste", "zona": "sala", "pressao_externa_Pa": -4.0,
              "area_m2": 1.0, "cd": .6, "rho_kg_m3": 1.2}])
        vazoes = [a["vazao_entrando_kg_s"] for a in rede["aberturas"]]
        self.assertAlmostEqual(sum(vazoes), 0.0, places=8)
        self.assertGreater(vazoes[0], 0.0)
        self.assertLess(vazoes[1], 0.0)

    def test_rede_recusa_zona_sem_saida(self):
        with self.assertRaises(ValueError):
            aberturas.resolve_rede_pressao(["a", "b"], [
                {"nome": "x", "zona": "a", "pressao_externa_Pa": 0.0,
                 "area_m2": 1.0, "cd": .6, "rho_kg_m3": 1.2}])

    def test_rede_porta_transporta_entre_duas_zonas(self):
        externas = [
            {"nome": "a_entrada", "zona": "a", "pressao_externa_Pa": 6.0,
             "area_m2": 1.0, "cd": .6, "rho_kg_m3": 1.2},
            {"nome": "b_saida", "zona": "b", "pressao_externa_Pa": -6.0,
             "area_m2": 1.0, "cd": .6, "rho_kg_m3": 1.2}]
        interna = [{"nome": "porta", "zona_a": "a", "zona_b": "b",
                    "area_m2": 1.0, "cd": .6, "rho_kg_m3": 1.2}]
        rede = aberturas.resolve_rede_pressao(["a", "b"], externas, interna)
        porta = rede["aberturas_internas"][0]["vazao_a_para_b_kg_s"]
        self.assertGreater(porta, 0.0)
        entradas = dict((x["zona"], x["vazao_entrando_kg_s"])
                        for x in rede["aberturas"])
        self.assertAlmostEqual(entradas["a"] - porta, 0.0, places=8)
        self.assertAlmostEqual(entradas["b"] + porta, 0.0, places=8)

    def test_rede_densa_com_busca_de_passo(self):
        zonas = ["z{}".format(i) for i in range(20)]
        externas = [{"nome": "e{}".format(i), "zona": zona,
                      "pressao_externa_Pa": 8.0 if i % 2 else -8.0,
                      "area_m2": 2.0, "cd": .6, "rho_kg_m3": 1.2}
                     for i, zona in enumerate(zonas)]
        internas = [{"nome": "p{}".format(i), "zona_a": zonas[i],
                      "zona_b": zonas[(i + 1) % len(zonas)], "area_m2": 1.68,
                      "cd": .6, "rho_kg_m3": 1.2}
                     for i in range(len(zonas))]
        rede = aberturas.resolve_rede_pressao(zonas, externas, internas)
        massa = dict((z, 0.0) for z in zonas)
        for x in rede["aberturas"]:
            massa[x["zona"]] += x["vazao_entrando_kg_s"]
        for x in rede["aberturas_internas"]:
            massa[x["zona_a"]] -= x["vazao_a_para_b_kg_s"]
            massa[x["zona_b"]] += x["vazao_a_para_b_kg_s"]
        self.assertLess(max(abs(x) for x in massa.values()), 1e-8)


if __name__ == "__main__":
    unittest.main()

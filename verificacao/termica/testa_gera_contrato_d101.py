#!/usr/bin/env python3
"""Gerador de contrato por zona D101 e regra de fatia do oraculo."""
import copy
import os
import sys
import unittest

RAIZ = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../.."))
for sub in ("termica", "geometria", "verificacao/termica",
            "microclimaQuarteiraoCpp/execucao"):
    sys.path.insert(0, os.path.join(RAIZ, sub))
import fatias
import gera_contrato_d101
import gera_referencia_composicao_cpp as comp


class TestaFatias(unittest.TestCase):
    def test_declarada_vale_mais_que_o_sufixo(self):
        self.assertEqual(fatias.fatia_da_zona({"nome": "x_q1", "fatia": 6}), 6)

    def test_sufixo_legado(self):
        self.assertEqual(fatias.fatia_da_zona({"nome": "terreo_q3"}), 3)

    def test_sem_fatia_nem_sufixo_e_erro(self):
        for zona in ({"nome": "terreo"}, {"nome": "z", "fatia": -1},
                     {"nome": "z", "fatia": "1"}, {"nome": "z", "fatia": True}):
            with self.assertRaises(ValueError):
                fatias.fatia_da_zona(zona)

    def test_peso_alem_do_vetor_e_zero(self):
        self.assertEqual(fatias.peso_da_fatia([1.0], 2), 0.0)
        self.assertEqual(fatias.peso_da_fatia([0.0, 1.0], 1), 1.0)


class TestaGerador(unittest.TestCase):
    def setUp(self):
        self.contrato, _ = comp.monta_contrato()

    def test_forma(self):
        zonas = [z for c in self.contrato["casas"] for z in c["zonas"]]
        self.assertEqual(len(zonas), 11)
        self.assertTrue(all("_q" not in z["nome"] for z in zonas))
        for casa in self.contrato["casas"]:
            self.assertEqual(sorted(z["fatia"] for z in casa["zonas"]),
                             list(range(len(casa["zonas"]))))
        for patch, pesos in self.contrato["pesos_declarados"].items():
            self.assertAlmostEqual(sum(pesos), 1.0, places=12, msg=patch)

    def test_patch_dividido(self):
        pesos = self.contrato["pesos_declarados"]["predio-17_terreo_sul"]
        self.assertEqual(sorted(w for w in pesos if w > 0), [0.5, 0.5])

    def test_independe_da_ordem_da_envoltoria(self):
        original = comp.ENVOLTORIA
        try:
            comp.ENVOLTORIA = tuple(reversed(original))
            invertido, _ = comp.monta_contrato()
        finally:
            comp.ENVOLTORIA = original
        self.assertEqual(invertido["pesos_declarados"],
                         self.contrato["pesos_declarados"])

    def recusa(self, alteracao, trecho):
        dados = comp.composicao.composicao()
        entidades = comp.arq.valida(dados, comp.composicao.PARAMETROS)
        rede = comp.arq.rede_da_arquitetura(dados, entidades)
        envoltoria = [{"zona": "zona:casa-c/terreo/unico", "tipo": "parede",
                       "orientacao": "sul", "area_m2": 12.0, "patch": "p"}]
        alteracao(envoltoria)
        with self.assertRaises(ValueError) as erro:
            gera_contrato_d101.gera(rede, envoltoria)
        self.assertIn(trecho, str(erro.exception))

    def test_recusas(self):
        self.recusa(lambda e: e[0].update(peso=0.5), "somam")
        self.recusa(lambda e: e[0].update(zona="zona:x/y/z"), "inexistente")
        self.recusa(lambda e: e[0].update(tipo="vidro"), "desconhecido")
        self.recusa(lambda e: e.append(copy.deepcopy(e[0])), "mesma zona")
        self.recusa(lambda e: e.append(dict(e[0], zona="zona:casa-b/terreo/unico")),
                    "dois edificios")


if __name__ == "__main__":
    unittest.main()

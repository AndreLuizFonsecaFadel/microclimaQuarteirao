#!/usr/bin/env python3
"""Testes do pre-voo e do plano de execucao/pipeline_um_comando.py."""
import argparse
import os
import sys
import tempfile
import unittest

RAIZ = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../.."))
sys.path.insert(0, os.path.join(RAIZ, "execucao"))
import pipeline_um_comando as pipe


class Cenario(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = self.tmp.name
        self.ref = os.path.join(base, "ref")
        self.malha = os.path.join(base, "malha")
        self.libs = os.path.join(base, "libs")
        for pasta in (self.ref, self.libs, os.path.join(self.malha, "constant", "polyMesh")):
            os.makedirs(pasta)
        os.makedirs(os.path.join(self.ref, "processor0"))
        open(os.path.join(self.malha, "constant", "polyMesh", "boundary"), "w").close()
        for so in pipe.SOS:
            open(os.path.join(self.libs, so), "w").close()
        self.args = argparse.Namespace(
            referencia=self.ref, caso_malha=self.malha, bibliotecas=self.libs,
            composicao=None, solar_a=None, sem_solo=False, sem_faixas=False, simular=True,
            temperatura_profunda=293.15, tempo_vento=36000.0, intervalo_trocas=100,
            tempo="06:00:00", fracao_evaporativa_grama=0.0,
            absortancia_telhado=None)
        self.destinos = (os.path.join(base, "n_malha"), os.path.join(base, "n_cfd"))

    def tearDown(self):
        self.tmp.cleanup()

    def test_pre_voo_aceita_referencia_decomposta(self):
        pipe.pre_voo(self.args, *self.destinos)

    def test_recusa_malha_decomposta_destino_existente_e_lib_ausente(self):
        os.makedirs(os.path.join(self.malha, "processor0"))
        os.makedirs(self.destinos[1])
        os.remove(os.path.join(self.libs, pipe.SOS[0]))
        with self.assertRaises(pipe.PreVoo) as ctx:
            pipe.pre_voo(self.args, *self.destinos)
        texto = str(ctx.exception)
        self.assertIn("ja decomposto", texto)
        self.assertIn("destino existe", texto)
        self.assertIn(pipe.SOS[0], texto)

    def test_plano_com_e_sem_solo(self):
        com = pipe.plano(self.args, *self.destinos)
        self.assertEqual([n for n, _ in com], ["solo", "vento_congelado", "submissao"])
        self.assertIn(self.destinos[0], com[1][1])
        self.assertIn("--remapa-tolerante", com[1][1])
        self.args.sem_solo = True
        sem = pipe.plano(self.args, *self.destinos)
        self.assertEqual([n for n, _ in sem], ["vento_congelado", "submissao"])
        self.assertIn(self.malha, sem[0][1])
        self.assertNotIn("--remapa-tolerante", sem[0][1])

    def test_ajuste_solar_troca_so_a_linha_a(self):
        os.makedirs(os.path.join(self.malha, "constant"), exist_ok=True)
        caminho = os.path.join(self.malha, "constant", "radiationProperties")
        with open(caminho, "w") as arquivo:
            arquivo.write("c\n{\n    A               2229.78119355;\n    B               0.142;\n"
                          "    absorptionEmissionModel none;\n}\n")
        anterior = pipe.ajusta_solar_a(self.malha, 1230.0)
        self.assertEqual(anterior, "2229.78119355")
        with open(caminho) as arquivo:
            texto = arquivo.read()
        self.assertIn("A               1230.0;", texto)
        self.assertIn("B               0.142;", texto)
        with open(caminho, "w") as arquivo:
            arquivo.write("sem coeficiente\n")
        with self.assertRaises(ValueError):
            pipe.ajusta_solar_a(self.malha, 1230.0)

    def test_plano_inclui_ajuste_solar_antes_da_submissao(self):
        self.args.solar_a = 1230.0
        nomes = [n for n, _ in pipe.plano(self.args, *self.destinos)]
        self.assertEqual(nomes, ["solo", "vento_congelado", "ajuste_solar", "submissao"])

    def test_plano_propaga_opcoes_fisicas_opt_in(self):
        self.args.fracao_evaporativa_grama = 0.6
        self.args.absortancia_telhado = 0.4
        comando = pipe.plano(self.args, *self.destinos)[0][1]
        self.assertIn("--fracao-evaporativa-grama", comando)
        self.assertIn("0.6", comando)
        self.assertIn("--absortancia-telhado", comando)
        self.assertIn("0.4", comando)

    def test_composicao_invalida_barra_o_pre_voo(self):
        caminho = os.path.join(self.tmp.name, "c.json")
        with open(caminho, "w") as arquivo:
            arquivo.write("{}")
        self.args.composicao = caminho
        with self.assertRaisesRegex(pipe.PreVoo, "composicao invalida"):
            pipe.pre_voo(self.args, *self.destinos)


if __name__ == "__main__":
    unittest.main()

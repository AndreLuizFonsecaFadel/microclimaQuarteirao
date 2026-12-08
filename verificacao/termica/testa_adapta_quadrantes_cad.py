#!/usr/bin/env python3
"""Teste da adaptacao das areas internas e da cobertura do CAD."""
import copy
import hashlib
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

RAIZ = os.path.normpath(os.path.join(os.path.dirname(__file__), "../.."))
sys.path.insert(0, os.path.join(RAIZ, "termica"))
import adapta_quadrantes_cad as cad


class TesteCad(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        with open(os.path.join(self.tmp.name, "e4_casas_cad.brep"), "wb") as arquivo:
            arquivo.write(b"brep de teste")
        sha = hashlib.sha256(b"brep de teste").hexdigest()
        self.inv = {"brep": {"sha256": sha}, "volumes": [], "entidades": []}
        zonas = []
        ligacoes = []
        for andar in ("terreo", "superior"):
            for i, quadrante in enumerate(cad.QUADRANTES):
                self.inv["volumes"].append({
                    "rotulo": "zona:c/{}/{}".format(andar, quadrante),
                    "volume_m3": 76.4 if andar == "terreo" and i == 0 else 75.6})
                componentes = ([{"nome": "piso_solo", "orientacao": "solo",
                                 "area_m2": 1}] if andar == "terreo" else [])
                if andar == "superior":
                    componentes.append({"nome": "telhado_leste",
                                        "orientacao": "telhado_leste", "area_m2": 1})
                zonas.append({"nome": "{}_q{}".format(andar, i),
                              "componentes": componentes, "volume_ar_m3": 1})
            for j, (a, b) in enumerate(((0, 1), (2, 3), (0, 2), (1, 3))):
                nomes = ["zona:c/{}/{}".format(andar, cad.QUADRANTES[x]) for x in (a, b)]
                for subtipo, area in (("parede_interna", 10.92), ("porta", 1.68)):
                    self.inv["entidades"].append({
                        "id": "{}-{}-{}".format(subtipo, andar, j), "subtipo": subtipo,
                        "tipo": "porta" if subtipo == "porta" else "parede",
                        "area_m2": area, "zonas_conectadas": nomes})
                ligacoes.append({"nome": "parede_{}_q{}_q{}".format(andar, a, b),
                                 "zona_a": "{}_q{}".format(andar, a),
                                 "zona_b": "{}_q{}".format(andar, b), "area_m2": 1,
                                 "resistencia_condutiva_m2K_W": 0.3})
        for i, quadrante in enumerate(cad.QUADRANTES):
            self.inv["entidades"].append({
                "id": "laje-" + quadrante, "subtipo": "laje", "tipo": "laje",
                "area_m2": 23 if i == 0 else 27,
                "zonas_conectadas": ["zona:c/{}/{}".format(andar, quadrante)
                                      for andar in ("terreo", "superior")]})
            ligacoes.append({"nome": "laje_q{}".format(i),
                             "zona_a": "terreo_q{}".format(i),
                             "zona_b": "superior_q{}".format(i), "area_m2": 1})
        self.inv["entidades"].append({
            "id": "entidade:c/terreo/piso/piso-solo",
            "zonas_conectadas": ["zona:c/terreo/" + q for q in cad.QUADRANTES],
            "faces": [{"cdg": [i // 2, i % 2, 0], "area": 27 + i}
                      for i in range(4)]})
        self.contrato = {"casas": [{"nome": "C", "zonas": zonas,
                                    "acoplamentos_interzonais": ligacoes}],
                         "quadrantes": {}}
        self.caminho = os.path.join(self.tmp.name, "inventario.json")
        self.patch = mock.patch.object(cad, "CAD", self.tmp.name)
        self.patch.start()
        self.addCleanup(self.patch.stop)

    def grava(self):
        with open(self.caminho, "w") as arquivo:
            json.dump(self.inv, arquivo)

    def test_areas_conexoes_e_abertura(self):
        self.grava()
        resultado = cad.adapta(copy.deepcopy(self.contrato), self.caminho)
        casa = resultado["casas"][0]
        self.assertEqual(casa["zonas"][0]["volume_ar_m3"], 76.4)
        self.assertEqual([z["componentes"][0]["area_m2"] for z in casa["zonas"][:4]],
                         [27, 28, 29, 30])
        ligacoes = {x["nome"]: x for x in casa["acoplamentos_interzonais"]}
        self.assertEqual(ligacoes["laje_q0"]["area_m2"], 23)
        self.assertEqual(ligacoes["parede_terreo_q0_q1"]["area_m2"], 10.92)
        porta = ligacoes["porta_terreo_q0_q1"]
        self.assertEqual(porta["area_m2"], 1.68)
        self.assertEqual(porta["resistencia_condutiva_m2K_W"], 0.3)
        self.assertEqual((porta["zona_a"], porta["zona_b"]), ("terreo_q0", "terreo_q1"))

    def test_recusa_interface_ambigua_e_brep_errado(self):
        self.inv["entidades"].append(copy.deepcopy(self.inv["entidades"][0]))
        self.grava()
        with self.assertRaisesRegex(ValueError, "IDs duplicados"):
            cad.adapta(copy.deepcopy(self.contrato), self.caminho)
        self.inv["entidades"].pop()
        self.inv["brep"]["sha256"] = "incorreto"
        self.grava()
        with self.assertRaisesRegex(ValueError, "BREP"):
            cad.adapta(copy.deepcopy(self.contrato), self.caminho)

    def test_cumeeira_criada_no_pavimento_de_cobertura(self):
        contrato = {"casas": [{"nome": "C", "zonas": [
            {"componentes": []},
            {"componentes": [{"nome": "telhado_leste", "orientacao": "telhado_leste"}]}]}]}
        cad.acrescenta_cumeeiras(contrato)
        zonas = contrato["casas"][0]["zonas"]
        self.assertEqual(zonas[0]["componentes"], [])
        self.assertEqual(zonas[1]["componentes"][-1]["nome"], "telhado_cumeeira")

    def test_recusa_conectividade_de_patch_divergente(self):
        self.inv["entidades"].append({
            "id": "fachada", "grupo_fisico_salome": "casa_C_parede_sul",
            "zonas_conectadas": ["zona:c/terreo/sudoeste"]})
        self.contrato["casas"][0]["zonas"][0]["componentes"].append({
            "patch_cfd": "casa_C_parede_sul", "area_m2": 1})
        self.grava()
        cad.valida_vinculos(self.contrato, self.caminho)
        self.inv["entidades"][-1]["zonas_conectadas"] = ["zona:c/terreo/noroeste"]
        self.grava()
        with self.assertRaisesRegex(ValueError, "conectividade CAD"):
            cad.valida_vinculos(self.contrato, self.caminho)


if __name__ == "__main__":
    unittest.main()

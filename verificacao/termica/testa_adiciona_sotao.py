#!/usr/bin/env python3
"""Testes do sotao como zona termica unica por casa (termica/adiciona_sotao.py)."""
import copy
import os
import sys
import unittest

RAIZ = os.path.normpath(os.path.join(os.path.dirname(__file__), "../.."))
for pasta in ("termica", "verificacao/termica"):
    sys.path.insert(0, os.path.join(RAIZ, pasta))
import adiciona_sotao
import gera_contrato_cpp


def componente(nome, tipo, area, patch=None, **extra):
    c = {"nome": nome, "tipo": tipo, "orientacao": nome, "area_m2": area,
         "resistencia_condutiva_m2K_W": 0.3}
    if patch:
        c["patch_cfd"] = patch
    c.update(extra)
    return c


def zona(nome, area_telhado, patch_telhado):
    return {"nome": nome, "volume_ar_m3": 75.6,
            "condicoes_zona": {"cp_ar_J_kgK": 1005.0, "rho_ar_kg_m3": 1.2,
                               "distribuicao_solar_interna": "proporcional_area_opaca",
                               "fracao_janela_area_piso": 0.15,
                               "fracao_solar_transmitida_direta_ao_ar": 0.0,
                               "ganho_interno_convectivo_W": 0.0,
                               "renovacoes_ar_h": 1.0},
            "componentes": [componente("parede_sul", "parede", 10.0, "casa_A_parede_sul__x"),
                            componente("telhado_oeste", "telhado", area_telhado,
                                       patch_telhado),
                            componente("empena", "parede", 1.9,
                                       "casa_A_parede_sul__cobertura"),
                            componente("piso_solo", "piso", 27.0)]}


def contrato():
    return {"temperatura_ceu_K": 280.0, "pesos_declarados": {},
            "casas": [
                {"nome": "A", "cobertura": "telhado_2_aguas",
                 "zonas": [zona("terreo_q0", 25.0, "casa_A_telhado_oeste"),
                           zona("terreo_q1", 26.0, "casa_A_telhado_oeste")],
                 "acoplamentos_interzonais": []},
                {"nome": "D", "cobertura": "laje_exposta",
                 "zonas": [zona("terreo_q0", 27.0, "casa_D_laje")],
                 "acoplamentos_interzonais": []}]}


class Sotao(unittest.TestCase):
    def setUp(self):
        self.original = contrato()
        self.novo, self.feitas = adiciona_sotao.adiciona_sotao(
            copy.deepcopy(self.original), 2.0)
        self.casa = self.novo["casas"][0]
        self.sotao = self.casa["zonas"][-1]

    def test_so_casa_de_telhado(self):
        self.assertEqual(self.feitas, ["A"])
        self.assertEqual(self.novo["casas"][1], self.original["casas"][1])

    def test_cobertura_sai_dos_quadrantes_e_area_se_conserva(self):
        for z in self.casa["zonas"][:-1]:
            self.assertFalse(any(c["nome"] in ("telhado_oeste", "empena")
                                 for c in z["componentes"]))
        areas = {c["nome"]: c["area_m2"] for c in self.sotao["componentes"]}
        self.assertAlmostEqual(areas["telhado_oeste"], 51.0)
        self.assertAlmostEqual(areas["empena"], 3.8)
        self.assertEqual(len(self.sotao["componentes"]), 2)

    def test_zona_na_fatia_4_com_renovacao_pedida(self):
        self.assertEqual(self.sotao["nome"], "sotao")
        self.assertEqual(self.sotao["fatia"], 4)
        self.assertEqual(self.sotao["condicoes_zona"]["renovacoes_ar_h"], 2.0)
        self.assertGreater(self.sotao["volume_ar_m3"], 50.0)

    def test_forro_por_quadrante(self):
        forros = self.casa["acoplamentos_interzonais"]
        self.assertEqual([f["zona_a"] for f in forros], ["terreo_q0", "terreo_q1"])
        self.assertTrue(all(f["zona_b"] == "sotao" and f["area_m2"] == 27.0
                            for f in forros))

    def test_pesos_declarados_e_contrato(self):
        self.assertEqual(self.novo["pesos_declarados"]["casa_A_telhado_oeste"],
                         [0.0, 0.0, 0.0, 0.0, 1.0])
        linhas = gera_contrato_cpp.linhas_contrato(self.novo)
        self.assertIn("fatia 4", linhas)
        self.assertIn("pesos casa_A_telhado_oeste 0 0 0 0 1", linhas)

    def test_componentes_divergentes_recusados(self):
        ruim = contrato()
        ruim["casas"][0]["zonas"][1]["componentes"][1][
            "resistencia_condutiva_m2K_W"] = 0.4
        with self.assertRaises(ValueError):
            adiciona_sotao.adiciona_sotao(ruim)

    def test_nao_aplica_duas_vezes(self):
        with self.assertRaises(ValueError):
            adiciona_sotao.adiciona_sotao(self.novo)

    def test_volume_e_o_prisma_com_cumeeira_plana(self):
        geo = {"x0": 0.0, "x1": 9.0, "ya": 0.0, "yb": 12.0, "r": 1.35, "sv": 4.5}
        self.assertAlmostEqual(adiciona_sotao.volume_sotao(geo), 72.0)


if __name__ == "__main__":
    unittest.main()

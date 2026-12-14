#!/usr/bin/env python3
"""Testes da derivacao de superficies a partir da arquitetura D101
(termica/superficies_da_arquitetura.py) e da sua integracao em ``compoe``."""
import copy
import math
import os
import sys
import unittest

RAIZ = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../.."))
for sub in ("termica", "geometria", "verificacao/termica", "microclimaQuarteiraoCpp/execucao"):
    sys.path.insert(0, os.path.join(RAIZ, sub))
import composicao_termica as comp
import superficies_da_arquitetura as sup
import testa_composicao_generica as sintetica
from testa_composicao_termica import SOLO_PATCHES, T_SOLO, arquitetura


def soma(itens, **filtro):
    return sum(i["area_m2"] for i in itens
               if all(i.get(k) == v for k, v in filtro.items()))


def corredor():
    pav = sintetica.pavimento("x", "terreo", 0.0, 2.8, 8.0, 10.0, True)
    return {"versao": "arquitetura-parametrica-0.2", "id": "arquitetura:x",
            "limites": {"altera_envelope_externo": False,
                        "gera_grupos_fisicos_salome": False,
                        "gera_patches_openfoam": False},
            "edificios": [{"id": "edificio:x", "envelope_local_m": [8.0, 10.0],
                           "apartamentos": [{"id": "apartamento:x/principal",
                                             "pisos": [pav]}]}]}


class Derivacao(unittest.TestCase):
    def test_casa_com_sotao_fecha_o_perimetro_e_as_areas(self):
        dados = arquitetura(edificios=("casa-b",))
        itens = sup.deriva(dados, {"fracao_janela_parede": 0.25})
        terreo = [i for i in itens if i["zona"] == "zona:casa-b/terreo/unico"]
        sotao = [i for i in itens if i["zona"] == "zona:casa-b/sotao/unico"]
        bruta_terreo = soma(terreo, tipo="parede") + soma(terreo, tipo="janela")
        self.assertAlmostEqual(bruta_terreo, 24.0 * 2.6)
        self.assertAlmostEqual(soma(terreo, tipo="janela"), 0.25 * bruta_terreo)
        self.assertAlmostEqual(soma(terreo, tipo="piso_solo"), 36.0)
        self.assertEqual(soma(terreo, tipo="telhado"), 0.0)
        self.assertAlmostEqual(soma(sotao, tipo="telhado"), 36.0)
        self.assertEqual(soma(sotao, tipo="piso_solo"), 0.0)

    def test_inclinacao_aumenta_a_area_real_do_telhado(self):
        itens = sup.deriva(arquitetura(edificios=("casa-b",)),
                           {"inclinacao_telhado_graus": 30.0})
        self.assertAlmostEqual(soma(itens, tipo="telhado"), 36.0 / math.cos(math.radians(30)))

    def test_rotacao_gira_as_orientacoes(self):
        dados = arquitetura(edificios=("casa-c",))
        base = sup.deriva(dados, {"fracao_janela_parede": 0.0})
        girada = sup.deriva(dados, {"fracao_janela_parede": 0.0, "rotacao_graus": 90.0})
        orient = lambda itens: {i["orientacao"] for i in itens if i["tipo"] == "parede"}
        self.assertEqual(orient(base), {"sul", "oeste", "norte", "leste"})
        self.assertEqual(soma(girada, tipo="parede", orientacao="oeste"),
                         soma(base, tipo="parede", orientacao="sul"))
        with self.assertRaises(ValueError):
            sup.deriva(dados, {"rotacao_graus": 45.0})

    def test_porao_enterrado_vira_parede_enterrada_e_piso_solo(self):
        dados = arquitetura(edificios=("predio-17",))
        for apt in dados["edificios"][0]["apartamentos"]:
            if apt["id"].endswith("superior"):
                apt["pisos"] = []
                apt["componentes_verticais"] = []
        dados["edificios"][0]["apartamentos"] = [
            a for a in dados["edificios"][0]["apartamentos"] if a["pisos"]]
        dados["edificios"][0]["apartamentos"][0]["componentes_verticais"] = [
            c for c in dados["edificios"][0]["apartamentos"][0]["componentes_verticais"]]
        itens = sup.deriva(dados)
        porao = [i for i in itens if i["zona"] == "zona:predio-17/porao/unico"]
        self.assertAlmostEqual(soma(porao, tipo="parede_enterrada"), 36.0 * 2.3)
        self.assertAlmostEqual(soma(porao, tipo="piso_solo"), 80.0)
        self.assertEqual(soma(porao, tipo="parede"), 0.0)

    def test_piso_suspenso_sem_zona_abaixo_e_recusado(self):
        with self.assertRaisesRegex(ValueError, "suspenso"):
            sup.deriva(arquitetura(edificios=("predio-17",)))

    def test_patch_compartilhado_ganha_pesos_que_somam_um(self):
        itens = sup.deriva(corredor(), {"formato_patch": "{edificio}_{tipo}_{orientacao}"})
        oeste = [i for i in itens if i.get("patch") == "x_parede_oeste"]
        self.assertEqual(len(oeste), 2)
        self.assertAlmostEqual(sum(i["peso"] for i in oeste), 1.0)
        self.assertAlmostEqual(min(i["peso"] for i in oeste), 0.2)
        sul = [i for i in itens if i.get("patch") == "x_parede_sul"]
        self.assertEqual(len(sul), 1)
        self.assertNotIn("peso", sul[0])

    def test_opcao_invalida(self):
        for opcoes in ({"fracao_janela_parede": 1.0}, {"inclinacao_telhado_graus": 90},
                       {"nao_existe": 1}):
            with self.assertRaises(ValueError):
                sup.deriva(arquitetura(edificios=("casa-c",)), opcoes)


class IntegracaoComCompoe(unittest.TestCase):
    def doc(self, superficies):
        return {"versao": comp.VERSAO, "arquitetura": arquitetura(edificios=("casa-b", "casa-c")),
                "temperatura_ceu_K": 293.15,
                "solo": {"temperatura_profunda_K": T_SOLO,
                         "patches": copy.deepcopy(SOLO_PATCHES)},
                "superficies": superficies}

    def test_derivada_e_declarada_equivalente_dao_o_mesmo_contrato(self):
        opcoes = {"formato_patch": "{edificio}_{tipo}_{orientacao}"}
        derivada = comp.compoe(self.doc({"derivar": opcoes}))
        listada = comp.compoe(self.doc(
            sup.deriva(arquitetura(edificios=("casa-b", "casa-c")), opcoes)))
        self.assertEqual(derivada, listada)
        zonas = {z["nome"] for c in derivada["casas"] for z in c["zonas"]}
        self.assertIn("zona__casa-b__sotao__unico", zonas)

    def test_acrescentar_junta_superficie_declarada(self):
        extra = {"zona": "zona:casa-c/terreo/unico", "tipo": "parede",
                 "orientacao": "norte", "area_m2": 3.0}
        contrato = comp.compoe(self.doc({"derivar": {}, "acrescentar": [extra]}))
        zona = next(z for c in contrato["casas"] for z in c["zonas"]
                    if z["nome"] == "zona__casa-c__terreo__unico")
        self.assertIn(3.0, [round(k["area_m2"], 9) for k in zona["componentes"]])

    def test_formato_de_superficies_invalido(self):
        with self.assertRaises(ValueError):
            comp.compoe(self.doc({"derivar": {}, "outra": 1}))
        with self.assertRaises(ValueError):
            comp.compoe(self.doc("nada"))


if __name__ == "__main__":
    unittest.main()

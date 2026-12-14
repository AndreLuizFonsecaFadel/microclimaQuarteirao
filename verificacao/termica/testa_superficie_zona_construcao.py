#!/usr/bin/env python3
"""Testes da superficie-zona por construcao: dono da face, pesos declarados no
contrato e remapeamento de campos entre particionamentos de patch."""
import os
import sys
import unittest

RAIZ = os.path.normpath(os.path.join(os.path.dirname(__file__), "../.."))
for pasta in ("geometria/malhas_cad_e4", "geometria", "execucao", "verificacao/termica"):
    sys.path.insert(0, os.path.join(RAIZ, pasta))
import dono_da_face
import gera_contrato_cpp
import remapeia_campos_malha as remapa


class DonoDaFace(unittest.TestCase):
    def test_zona_laje_e_cobertura(self):
        self.assertEqual(dono_da_face.dono("g", ["fluido", "zona:a/terreo/sudeste"]),
                         ("zona", "zona:a/terreo/sudeste"))
        self.assertEqual(dono_da_face.dono("g", ["cobertura:a"]), ("cobertura", None))
        self.assertEqual(
            dono_da_face.dono("casa_C_parede_sul_terreo",
                              ["entidade:c/terreo-superior/laje/nordeste"]),
            ("zona", "zona:c/terreo/nordeste"))

    def test_ambiguo_recusado(self):
        with self.assertRaises(ValueError):
            dono_da_face.dono("g", ["zona:a/terreo/sudeste", "zona:a/terreo/nordeste"])

    def test_nome_ida_e_volta(self):
        nome = dono_da_face.nome_patch("casa_A_parede_sul", "zona", "zona:a/terreo/sudeste")
        self.assertEqual(nome, "casa_A_parede_sul__zona__a__terreo__sudeste")
        self.assertEqual(dono_da_face.zona_do_patch(nome),
                         ("casa_A_parede_sul", "zona:a/terreo/sudeste"))
        self.assertEqual(dono_da_face.zona_do_patch("casa_A_parede_sul__cobertura"),
                         ("casa_A_parede_sul", None))
        self.assertIsNone(dono_da_face.zona_do_patch("casa_A_parede_sul"))


class Contrato(unittest.TestCase):
    def test_pesos_declarados_viram_linhas(self):
        contrato = {"temperatura_ceu_K": 280.0, "casas": [],
                    "pesos_declarados": {"p__b": [0, 0, 1, 0], "p__a": [1, 0, 0, 0]}}
        linhas = [l for l in gera_contrato_cpp.linhas_contrato(contrato)
                  if l.startswith("pesos")]
        self.assertEqual(linhas, ["pesos p__a 1 0 0 0", "pesos p__b 0 0 1 0"])


CAMPO = """FoamFile
{
    class       volScalarField;
}
internalField   uniform 0;

boundaryField
{
    velho
    {
        type            calculated;
        value           nonuniform List<scalar> 
4
(
10
11
12
13
)
;
    }
    fixo
    {
        type            zeroGradient;
    }
}


// ************************************************************************* //
"""


class Remapeamento(unittest.TestCase):
    def test_reordena_valores_por_face_e_divide_patch(self):
        # origem: velho = faces 0..3, fixo vazio; destino: novo_b (2 faces) e
        # novo_a (2 faces), ordem trocada. mapa: face do destino -> face da origem
        patches_o = [("velho", 0, 4), ("fixo", 4, 0)]
        patches_d = [("novo_b", 0, 2), ("novo_a", 2, 2)]
        saida = remapa.remapeia_texto(CAMPO, [3, 1, 0, 2], patches_o, patches_d)
        self.assertIn("novo_b\n    {\n        type            calculated;"
                      "\n        value           nonuniform List<scalar> \n2\n(\n13\n11\n)\n;",
                      saida)
        self.assertIn("novo_a", saida)
        self.assertIn("2\n(\n10\n12\n)\n;", saida)
        self.assertNotIn("fixo", saida)   # patch ausente do destino nao e levado

    def test_lista_curta_em_uma_linha(self):
        curto = CAMPO.replace(
            "value           nonuniform List<scalar> \n4\n(\n10\n11\n12\n13\n)\n;",
            "value           nonuniform List<vector> 4((1 0 0) (2 0 0) (3 0 0) (4 0 0));")
        saida = remapa.remapeia_texto(
            curto, [3, 1, 0, 2], [("velho", 0, 4), ("fixo", 4, 0)],
            [("novo_b", 0, 2), ("novo_a", 2, 2)])
        self.assertIn("nonuniform List<vector> 2((4 0 0) (2 0 0));", saida)
        self.assertIn("nonuniform List<vector> 2((1 0 0) (3 0 0));", saida)

    def test_patch_de_dois_origens_e_recusado(self):
        patches_o = [("a", 0, 1), ("b", 1, 1)]
        with self.assertRaises(ValueError):
            remapa.remapeia_texto(
                CAMPO.replace("velho", "a").replace("fixo", "b"),
                [0, 1], patches_o, [("c", 0, 2)])


if __name__ == "__main__":
    unittest.main()

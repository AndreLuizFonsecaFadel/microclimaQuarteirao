#!/usr/bin/env python3
"""Teste das leituras e do casamento patch <-> entidade D101 do validador."""
import os
import sys
import tempfile
import unittest

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import valida_caso_d101 as v

BOUNDARY = """FoamFile { version 2.0; }
2
(
    parede_a
    {
        type            wall;
        nFaces          10;
        startFace       100;
    }
    entrada
    {
        type            patch;
        nFaces          0;
        startFace       110;
    }
)
"""

LOG = """Mesh stats
    cells:            94478
boundary patches: 62
    Cell determinant (wellposedness) : minimum: 0.000976445 average: 0.18
 ***Cells with small determinant (< 0.001) found, number of cells: 1
 ***Concave cells (using face planes) found, number of cells: 3562
Failed 2 mesh checks.
End
"""


def manifesto(patches):
    entidades = [{"id": "entidade:" + p, "tipo": "parede", "papel_termico": "x",
                  "vinculos_malha": [{"patch_openfoam": p, "grupo_fisico_salome": "g_" + p}]}
                 for p in patches]
    return {"entidades": entidades}


class TesteValidador(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def test_boundary_le_tipo_e_faces(self):
        with open(os.path.join(self.tmp.name, "boundary"), "w") as arquivo:
            arquivo.write(BOUNDARY)
        patches = v.le_boundary(self.tmp.name)
        self.assertEqual([p["patch_openfoam"] for p in patches], ["parede_a", "entrada"])
        self.assertEqual(patches[0]["n_faces"], 10)
        self.assertEqual(patches[1]["primeira_face"], 110)

    def test_checkmesh_classifica_achados(self):
        caminho = os.path.join(self.tmp.name, "log")
        with open(caminho, "w") as arquivo:
            arquivo.write(LOG)
        r = v.le_checkmesh(caminho)
        self.assertEqual(r["n_celulas"], 94478)
        self.assertEqual(r["n_falhas"], 2)
        self.assertFalse(r["mesh_ok"])
        self.assertTrue(r["terminou"])
        self.assertEqual(sorted(a["tipo"] for a in r["achados"]), ["concavas", "determinante"])
        self.assertEqual(dict((a["tipo"], a["n"]) for a in r["achados"])["concavas"], 3562)

    def test_patch_sem_entidade_e_entidade_sem_patch_sao_denunciados(self):
        patches = [{"patch_openfoam": "parede_a", "tipo": "wall", "n_faces": 10,
                    "primeira_face": 0},
                   {"patch_openfoam": "intruso", "tipo": "wall", "n_faces": 0,
                    "primeira_face": 10}]
        linhas, _, sem_entidade, sem_patch, duplicados, zeros = v.patches_e_entidades(
            manifesto(["parede_a", "fantasma"]), patches)
        self.assertEqual([l["entidade_id"] for l in linhas], ["entidade:parede_a"])
        self.assertEqual(sem_entidade, ["intruso"])
        self.assertEqual(sem_patch, ["fantasma"])
        self.assertEqual(duplicados, [])
        self.assertEqual(zeros, ["intruso"])

    def test_vinculo_duplicado_e_detectado(self):
        m = manifesto(["parede_a"])
        m["entidades"].append(dict(m["entidades"][0], id="entidade:outra"))
        _, _, _, _, duplicados, _ = v.patches_e_entidades(m, [])
        self.assertEqual(duplicados, ["parede_a"])


if __name__ == "__main__":
    unittest.main()

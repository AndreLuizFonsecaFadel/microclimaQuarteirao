#!/usr/bin/env python3
"""Testes do chao acoplado: termica/adiciona_solo.py, execucao/prepara_solo_cad.py
(edicao dos dicionarios) e a fusao de patches em execucao/remapeia_campos_malha.py."""
import copy
import json
import os
import sys
import tempfile
import unittest

RAIZ = os.path.normpath(os.path.join(os.path.dirname(__file__), "../.."))
for pasta in ("termica", "execucao", "malha", "verificacao/termica"):
    sys.path.insert(0, os.path.join(RAIZ, pasta))
import adiciona_solo
import prepara_solo_cad
import remapeia_campos_malha
import composicao_termica
import extrai_temperaturas_sotao

SOLO = {"temperatura_profunda_K": 293.15,
        "patches": [{"patch": "terreno_grama", "material": "grama", "area_m2": 100.0},
                    {"patch": "rua_asfalto", "material": "asfalto", "area_m2": 20.0}]}
BASE = {"temperatura_ceu_K": 280.0, "casas": [{"nome": "A", "zonas": []}],
        "pesos_declarados": {"casa_A_parede_sul": [1.0]}}


class AcrescentaSolo(unittest.TestCase):
    def test_casa_solo_e_pesos_por_patch(self):
        novo = adiciona_solo.acrescenta(BASE, SOLO)
        self.assertEqual([c["nome"] for c in novo["casas"]], ["A", "solo"])
        self.assertEqual(set(novo["pesos_declarados"]),
                         {"casa_A_parede_sul", "terreno_grama", "rua_asfalto"})
        zonas = {z["nome"]: z for z in novo["casas"][1]["zonas"]}
        self.assertEqual(sorted(zonas), ["zona__solo__rua-asfalto__unico",
                                         "zona__solo__terreno-grama__unico"])
        componente = zonas["zona__solo__rua-asfalto__unico"]["componentes"][0]
        self.assertEqual(componente["patch_cfd"], "rua_asfalto")
        self.assertAlmostEqual(componente["area_m2"], 20.0)

    def test_nao_altera_a_entrada(self):
        copia = copy.deepcopy(BASE)
        adiciona_solo.acrescenta(BASE, SOLO)
        self.assertEqual(BASE, copia)

    def test_recusa_solo_duplicado_e_patch_ja_declarado(self):
        novo = adiciona_solo.acrescenta(BASE, SOLO)
        with self.assertRaises(ValueError):
            adiciona_solo.acrescenta(novo, SOLO)
        ocupado = copy.deepcopy(BASE)
        ocupado["pesos_declarados"]["rua_asfalto"] = [1.0]
        with self.assertRaises(ValueError):
            adiciona_solo.acrescenta(ocupado, SOLO)

    def test_material_desconhecido(self):
        ruim = copy.deepcopy(SOLO)
        ruim["patches"][0]["material"] = "lava"
        with self.assertRaises((ValueError, KeyError)):
            composicao_termica.contrato_do_solo(ruim, 280.0)


class AreasDaMalha(unittest.TestCase):
    def test_area_por_patch_e_recusa_de_patch_ausente(self):
        pontos = [(0, 0, 0), (2, 0, 0), (2, 3, 0), (0, 3, 0)]
        orig = (adiciona_solo.confere_malha.le_pontos,
                adiciona_solo.confere_malha.le_todas_as_faces,
                adiciona_solo.confere_malha.le_boundary)
        adiciona_solo.confere_malha.le_pontos = lambda pm: pontos
        adiciona_solo.confere_malha.le_todas_as_faces = lambda pm: [(0, 1, 2, 3)]
        adiciona_solo.confere_malha.le_boundary = lambda pm: [("terreno_grama", 0, 1),
                                                              ("vazio", 1, 0)]
        try:
            areas = adiciona_solo.areas_dos_patches("x", ["terreno_grama"])
            self.assertAlmostEqual(areas["terreno_grama"], 6.0)
            with self.assertRaises(ValueError):
                adiciona_solo.areas_dos_patches("x", ["nao_existe"])
            with self.assertRaises(ValueError):
                adiciona_solo.areas_dos_patches("x", ["vazio"])
        finally:
            (adiciona_solo.confere_malha.le_pontos,
             adiciona_solo.confere_malha.le_todas_as_faces,
             adiciona_solo.confere_malha.le_boundary) = orig


class EdicaoDeDicionarios(unittest.TestCase):
    def escreve(self, base, caminho, texto):
        destino = os.path.join(base, caminho)
        os.makedirs(os.path.dirname(destino), exist_ok=True)
        with open(destino, "w") as arquivo:
            arquivo.write(texto)
        return destino

    def test_temperatura_acopla_garagem_como_calcada(self):
        with tempfile.TemporaryDirectory() as base:
            self.escreve(base, "0/T", (
                "    terreno_grama { type fixedValue; value uniform 293.15; }\n"
                "    rua_asfalto { type fixedValue; value uniform 293.15; }\n"
                "    \"(calcada|garagem_.*)\" { type fixedValue; value uniform 293.15; }\n"))
            prepara_solo_cad.troca_bloco_t(base, "290", ("garagem_A",))
            with open(os.path.join(base, "0/T")) as arquivo:
                texto = arquivo.read()
            self.assertEqual(texto.count("externalCoupledTemperature"), 4)
            self.assertIn("garagem_A\n    {\n        type externalCoupledTemperature;", texto)
            self.assertNotIn("calcada|garagem", texto)

    def test_dicionario_irreconhecivel_aborta(self):
        with tempfile.TemporaryDirectory() as base:
            self.escreve(base, "0/T", "    terreno_grama { type fixedValue; }\n")
            with self.assertRaises(ValueError):
                prepara_solo_cad.troca_bloco_t(base, "290")

    def test_radiacao_por_material_e_garagem_intacta(self):
        with tempfile.TemporaryDirectory() as base:
            self.escreve(base, "constant/boundaryRadiationProperties",
                         "\"(terreno_grama|rua_asfalto|calcada|garagem_.*)\"\n{\n"
                         "    type opaqueDiffusive;\n"
                         "    wallAbsorptionEmissionModel\n"
                         "    { type multiBandAbsorption; emissivity (0.90); absorptivity (0.60); }\n}\n")
            prepara_solo_cad.troca_radiacao(
                base, prepara_solo_cad.materiais.carrega(),
                prepara_solo_cad.MATERIAL_DO_PATCH + (("garagem_A", "concreto"),))
            with open(os.path.join(base, "constant/boundaryRadiationProperties")) as arq:
                texto = arq.read()
            self.assertIn("emissivity (0.95); absorptivity (0.78)", texto)
            self.assertIn("emissivity (0.93); absorptivity (0.85)", texto)
            self.assertIn("garagem_A", texto)
            self.assertIn("emissivity (0.9); absorptivity (0.6)", texto)
            self.assertNotIn('"(terreno_grama|rua_asfalto|calcada|garagem_.*)"', texto)

    def test_opcoes_fisicas_sao_opt_in_e_so_alteram_caso_novo(self):
        with tempfile.TemporaryDirectory() as base:
            self.escreve(base, "constant/boundaryRadiationProperties", (
                '"casa_.*telhado.*"\n{ absorptivity (0.60); }\n'
                '"casa_.*laje_cobertura.*"\n{ absorptivity (0.60); }\n'))
            self.escreve(base, "caso_quadrantes.json", json.dumps({"casas": [
                {"nome": "solo", "zonas": [{"material": "grama",
                 "componentes": [{}]}]}]}))
            prepara_solo_cad.aplica_opcoes_fisicas(base, 0.6, 0.4)
            with open(os.path.join(base, "constant", "boundaryRadiationProperties")) as arquivo:
                texto = arquivo.read()
            self.assertEqual(texto.count("absorptivity (0.4)"), 2)
            with open(os.path.join(base, "caso_quadrantes.json")) as arquivo:
                dados = json.load(arquivo)
            self.assertEqual(dados["casas"][0]["zonas"][0]["componentes"][0][
                "fracao_evaporativa_solar"], 0.6)
            with self.assertRaises(ValueError):
                prepara_solo_cad.aplica_opcoes_fisicas(base, 1.1, None)

    def test_controle_aceita_ancora_sem_sufixo_de_cobertura(self):
        with tempfile.TemporaryDirectory() as base:
            self.escreve(base, "system/controlDict", (
                '    qParede\n    {\n        patches         ( "casa_.*" );\n    }\n'
                '    media_casa_A_parede_norte\n    {\n    }\n'))
            prepara_solo_cad.troca_controle(base, prepara_solo_cad.MATERIAL_DO_PATCH)
            with open(os.path.join(base, "system", "controlDict")) as arquivo:
                texto = arquivo.read()
            self.assertIn("media_terreno_grama", texto)


def campo(blocos_por_patch):
    corpo = "".join("    {}\n    {{\n{}\n    }}\n".format(n, b)
                    for n, b in blocos_por_patch)
    return "FoamFile\n{\n}\n\nboundaryField\n{\n" + corpo + "}\n"


def lista(valores):
    return "        value nonuniform List<scalar> \n{}\n(\n{}\n)\n;".format(
        len(valores), "\n".join(valores))


class FusaoDePatches(unittest.TestCase):
    # origem: a (faces 4,5) e b (face 6); destino: c = {b, a1}, d = {a0}
    MAPA = [0, 1, 2, 3, 6, 5, 4]
    PO = [("a", 4, 2), ("b", 6, 1)]
    PD = [("c", 4, 2), ("d", 6, 1)]

    def texto(self, tipo_b="fixed"):
        return campo([("a", "        type fixed;\n" + lista(["10", "11"])),
                      ("b", "        type {};\n".format(tipo_b) + lista(["20"]))])

    def test_valores_por_face_vem_de_cada_origem(self):
        saida = remapeia_campos_malha.remapeia_texto(
            self.texto(), self.MAPA, self.PO, self.PD)
        blocos = saida.split("    d\n")
        self.assertIn("20\n11", blocos[0])
        self.assertIn("10", blocos[1])

    def test_tipos_diferentes_abortam_salvo_tolerante(self):
        with self.assertRaises(ValueError):
            remapeia_campos_malha.remapeia_texto(
                self.texto("outro"), self.MAPA, self.PO, self.PD)
        saida = remapeia_campos_malha.remapeia_texto(
            self.texto("outro"), self.MAPA, self.PO, self.PD, tolerante=True)
        self.assertIn("20\n11", saida)


class IdDaZonaDoSolo(unittest.TestCase):
    def test_zona_do_solo_vira_id_d101(self):
        self.assertEqual(
            extrai_temperaturas_sotao.id_zona("solo", "zona__solo__rua-asfalto__unico"),
            "zona:solo/rua-asfalto/unico")

    def test_legado_continua(self):
        self.assertEqual(extrai_temperaturas_sotao.id_zona("A", "terreo_q3"),
                         "zona:a/terreo/nordeste")


if __name__ == "__main__":
    unittest.main()

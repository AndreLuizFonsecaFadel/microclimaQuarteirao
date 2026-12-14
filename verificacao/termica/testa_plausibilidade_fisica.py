#!/usr/bin/env python3
"""Testes de verificacao/termica/valida_plausibilidade_fisica.py com rodada sintetica."""
import json
import os
import sys
import tempfile
import unittest

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import valida_plausibilidade_fisica as v


def troca(t, ar_sotao, ar_topo, telhado, residuo=0.0):
    def zona(nome, ar, sup):
        return {"nome": nome, "temperatura_ar_interno_K": ar, "superficies": sup}
    casa = {"nome": "A", "residuo_maximo_final_W_m2": residuo, "zonas": [
        zona("terreo_q0", ar_topo, [{"nome": "parede_x", "temperatura_face_interna_K": ar_topo}]),
        zona("sotao", ar_sotao, [{"nome": "telhado_oeste", "temperatura_face_externa_K": telhado,
                                  "temperatura_face_interna_K": ar_sotao}])]}
    return {"tempo_transiente_s": t, "casas": [casa]}


def escreve(pasta, trocas):
    os.makedirs(os.path.join(pasta, "termica_trocas"))
    for i, dados in enumerate(trocas, 1):
        with open(os.path.join(pasta, "termica_trocas", "troca_{:04d}.json".format(i)), "w") as f:
            json.dump(dados, f)


def por_nome(criterios):
    return {c["criterio"]: c["resultado"] for c in criterios}


class Plausibilidade(unittest.TestCase):
    def test_rodada_plausivel_passa(self):
        with tempfile.TemporaryDirectory() as tmp:
            escreve(tmp, [troca(0, 293.15, 293.15, 293.15),
                          troca(3600, 300.0, 295.0, 330.0),
                          troca(7200, 310.0, 297.0, 320.0)])
            r = por_nome(v.confere(v.le_rodada(tmp)))
        self.assertEqual(set(r.values()), {"ok"}, r)

    def test_telhado_acima_do_teto_e_residuo_alto_sao_acusados(self):
        with tempfile.TemporaryDirectory() as tmp:
            escreve(tmp, [troca(0, 293.15, 293.15, 293.15),
                          troca(3600, 300.0, 295.0, 400.0, residuo=0.5)])
            r = por_nome(v.confere(v.le_rodada(tmp)))
        self.assertEqual(r["faixa_superficie"], "aviso")
        self.assertEqual(r["residuo"], "falha")

    def test_sotao_mais_frio_que_o_topo_e_aviso(self):
        with tempfile.TemporaryDirectory() as tmp:
            escreve(tmp, [troca(0, 293.15, 293.15, 293.15), troca(3600, 296.0, 300.0, 330.0)])
            r = por_nome(v.confere(v.le_rodada(tmp)))
        self.assertEqual(r["sotao_vs_topo[zona:a]"], "aviso")

    def test_comparacao_por_id_e_grade_comum(self):
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            escreve(a, [troca(0, 293.15, 293.15, 293.15), troca(2880, 300.15, 295.15, 330.0)])
            escreve(b, [troca(0, 293.15, 293.15, 293.15), troca(2880, 298.15, 295.15, 330.0)])
            c = v.compara(v.le_rodada(a), v.le_rodada(b))
        zona = c["zonas"]["zona:a/sotao/unico"]
        self.assertAlmostEqual(zona["dif_K"], 2.0)
        self.assertAlmostEqual(zona["dif_pct"], 100.0 * 2.0 / 25.0)


if __name__ == "__main__":
    unittest.main()

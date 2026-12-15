#!/usr/bin/env python3
"""Testes do catalogo de materiais e da camada efetiva do solo."""
import cmath
import copy
import math
import os
import sys
import unittest

RAIZ = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../.."))
sys.path.insert(0, os.path.join(RAIZ, "termica"))
import materiais
import multizona_quadrantes
import modelo_zona

P = 86400.0
OMEGA = 2.0 * math.pi / P


def casa_de_um_componente(r, c, t_deep=293.15):
    comp = {"nome": "solo", "tipo": "piso", "orientacao": "terreno",
            "area_m2": 1.0, "temperatura_externa_K": t_deep,
            "resistencia_condutiva_m2K_W": r, "capacidade_areal_J_m2K": c,
            "h_interno_W_m2K": materiais.H_INTERNO_RESERVATORIO,
            "emissividade_interna": 0.9, "irradiancia_solar_W_m2": 0.0,
            "transmitancia_solar": 0.0, "absortancia_solar_externa": 0.6,
            "h_externo_W_m2K": 5.0, "emissividade_externa": 0.9,
            "fluxo_lw_externo_W_m2": 0.0,
            "fluxo_conveccao_externo_para_superficie_W_m2": 0.0,
            "fluxo_solar_absorvido_externo_W_m2": 0.0}
    cond = {"renovacoes_ar_h": 0.0, "rho_ar_kg_m3": 1.2, "cp_ar_J_kgK": 1005.0,
            "ganho_interno_convectivo_W": 0.0,
            "fracao_solar_transmitida_direta_ao_ar": 0.0,
            "distribuicao_solar_interna": "proporcional_area_opaca",
            "temperatura_ar_imposta_K": t_deep}
    return {"nome": "solo", "troca_ar_interzonal_kg_s": 0.0,
            "acoplamentos_interzonais": [],
            "zonas": [{"nome": "s", "volume_ar_m3": 1.0, "condicoes_zona": cond,
                       "componentes": [comp]}]}


def resposta_harmonica(r, c, harmonico, amplitude=100.0, dias=4, dt=300.0):
    """Amplitude (K) e atraso (rad) de T da face externa sob fluxo senoidal.

    Roda o solver de zonas de producao (Python), passo a passo.
    """
    w = harmonico * OMEGA
    casa = casa_de_um_componente(r, c)
    res = multizona_quadrantes.resolve(copy.deepcopy(casa))
    estado = modelo_zona.extrai_estado_temico({"casas": [res]})["casas"]["solo"]
    n = int(dias * P / dt)
    ts = []
    for i in range(1, n + 1):
        casa["zonas"][0]["componentes"][0][
            "fluxo_solar_absorvido_externo_W_m2"] = amplitude * math.sin(w * i * dt)
        res = multizona_quadrantes.resolve(
            copy.deepcopy(casa), estado_anterior=estado, delta_t_s=dt)
        estado = modelo_zona.extrai_estado_temico({"casas": [res]})["casas"]["solo"]
        ts.append((i * dt, res["zonas"][0]["superficies"][0][
            "temperatura_face_externa_K"] - 293.15))
    # projeta o ultimo dia em seno e cosseno (T = a sin + b cos)
    ultimo = [(t, v) for t, v in ts if t > (dias - 1) * P]
    a = 2.0 * sum(v * math.sin(w * t) for t, v in ultimo) / len(ultimo)
    b = 2.0 * sum(v * math.cos(w * t) for t, v in ultimo) / len(ultimo)
    return math.hypot(a, b), math.atan2(-b, a)   # atraso: T ~ A sin(wt - fase)


def semi_infinito(k, rc, harmonico, amplitude=100.0):
    y = math.sqrt(k * rc) * cmath.sqrt(1j * harmonico * OMEGA)
    return amplitude / abs(y), cmath.phase(y)


class TestaMateriais(unittest.TestCase):
    def test_catalogo_carrega_e_declara_hipotese(self):
        dados = materiais.carrega()
        self.assertEqual(set(dados["materiais"]), {"grama", "asfalto", "concreto"})
        self.assertIn("HIPOTESE", dados["estado"])

    def test_catalogo_recusa_invalido(self):
        base = materiais.carrega()
        casos = [("absortancia_solar", 1.2), ("condutividade_W_mK", 0.0),
                 ("emissividade", -0.1), ("capacidade_volumetrica_J_m3K", "x")]
        for chave, valor in casos:
            dados = copy.deepcopy(base)
            dados["materiais"]["grama"][chave] = valor
            import json, tempfile
            with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
                json.dump(dados, f)
            try:
                with self.assertRaises(ValueError):
                    materiais.carrega(f.name)
            finally:
                os.unlink(f.name)
        with self.assertRaises(ValueError):
            materiais.propriedades("granito")

    def test_camada_casa_admitancia_diaria_exatamente(self):
        for k, rc in ((1.0, 2.0e6), (1.4, 2.0e6), (0.3, 1.0e6), (2.5, 2.4e6)):
            r, c = materiais.camada_efetiva(k, rc)
            y = materiais.admitancia_lumped(
                r, c, materiais.H_INTERNO_RESERVATORIO, OMEGA)
            alvo = math.sqrt(k * rc) * cmath.sqrt(1j * OMEGA)
            self.assertLess(abs(y - alvo) / abs(alvo), 1e-9)

    def test_espessura_efetiva_proxima_da_profundidade_de_penetracao(self):
        for k, rc in ((1.0, 2.0e6), (1.4, 2.0e6)):
            r, _ = materiais.camada_efetiva(k, rc)
            esperado = math.sqrt(k / rc * P / math.pi)
            self.assertAlmostEqual(r * k / esperado, 1.0, delta=0.03)

    def test_solver_reproduz_amplitude_e_fase_diaria_do_semi_infinito(self):
        for nome in ("grama", "concreto"):
            mat = materiais.propriedades(nome)
            amp, fase = resposta_harmonica(
                mat["resistencia_condutiva_m2K_W"], mat["capacidade_areal_J_m2K"], 1)
            ref_amp, ref_fase = semi_infinito(
                mat["condutividade_W_mK"], mat["capacidade_volumetrica_J_m3K"], 1)
            self.assertLess(abs(amp / ref_amp - 1.0), 0.01, nome)
            self.assertLess(abs(fase - ref_fase), 0.02, nome)

    def test_segundo_harmonico_tem_erro_conhecido(self):
        # Nao casado de proposito: registra o erro, que o relatorio cita
        mat = materiais.propriedades("grama")
        amp, fase = resposta_harmonica(
            mat["resistencia_condutiva_m2K_W"], mat["capacidade_areal_J_m2K"], 2)
        ref_amp, ref_fase = semi_infinito(
            mat["condutividade_W_mK"], mat["capacidade_volumetrica_J_m3K"], 2)
        print("2o harmonico (grama): amplitude {:+.1f} %, fase {:+.1f} graus".format(
            100 * (amp / ref_amp - 1.0), math.degrees(fase - ref_fase)))
        self.assertLess(abs(amp / ref_amp - 1.0), 0.15)

    def test_fluxo_latente_opt_in_remove_so_parcela_solar(self):
        c = casa_de_um_componente(0.1, 2e5)["zonas"][0]["componentes"][0]
        c["fluxo_solar_absorvido_externo_W_m2"] = 500.0
        c["fracao_evaporativa_solar"] = 0.6
        self.assertEqual(modelo_zona.fluxos_externos(c, 293.15)[1], 200.0)


if __name__ == "__main__":
    unittest.main()

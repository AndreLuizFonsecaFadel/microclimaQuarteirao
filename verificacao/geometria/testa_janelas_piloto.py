#!/usr/bin/env python3
"""Verifica a distribuicao e as restricoes das janelas do piloto."""
import copy
import collections
import os
import sys

ROOT = os.path.normpath(os.path.join(os.path.dirname(__file__), "../.."))
sys.path.insert(0, os.path.join(ROOT, "geometria"))
import gera_janelas_piloto as piloto
import gera_geometria as gg


def main():
    config = piloto.configura()
    grupos = piloto.janelas(config)
    if len(grupos) != 20 or sum(len(g["caixas_m"]) for g in grupos.values()) != 40:
        raise AssertionError("distribuicao de janelas incorreta")
    for nome, quantidade in (("A", 4), ("B", 4), ("C", 8), ("D", 4)):
        if sum(g["casa"] == nome for g in grupos.values()) != quantidade:
            raise AssertionError("grupos incorretos na casa " + nome)
    for chave, valor in (("largura_m", -1.0), ("altura_m", float("nan")),
                         ("inicio_fachada_9m_m", [1.0, 2.0])):
        invalido = copy.deepcopy(config)
        invalido[chave] = valor
        try:
            piloto.janelas(invalido)
        except ValueError:
            continue
        raise AssertionError("configuracao invalida aceita: " + chave)
    p = gg.le_parametros()
    dim = gg.dimensoes(p)
    casas = gg.le_casas()
    for nome in "ABCD":
        casa = gg.casa_geometria(nome, casas[nome], p, dim)
        anterior = gg.superficies_casa(casa)
        agora = gg.superficies_casa_com_janelas(casa, grupos)
        completo = [tri for conjunto in agora.values() for tri in conjunto]
        esperado = [tri for conjunto in anterior.values() for tri in conjunto]
        if abs(gg.volume_assinado(completo) - gg.volume_assinado(esperado)) > 1e-8:
            raise AssertionError("volume da casa alterado: " + nome)
        area_nova = sum(gg.area_e_caixa(v)[0] for v in agora.values())
        area_anterior = sum(gg.area_e_caixa(v)[0] for v in anterior.values())
        if abs(area_nova - area_anterior) > 1e-8:
            raise AssertionError("area total alterada: " + nome)
        arestas = collections.Counter()
        for tri in completo:
            for a, b in ((tri[0], tri[1]), (tri[1], tri[2]), (tri[2], tri[0])):
                arestas[tuple(sorted((a, b)))] += 1
        if any(n != 2 for n in arestas.values()):
            raise AssertionError("casca aberta ou com sobreposicao: " + nome)
    print("OK: 40 janelas, areas, volumes e cascas fechadas")


if __name__ == "__main__":
    main()
